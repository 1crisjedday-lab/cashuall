"""Limitador de tasa para endpoints sensibles.

Con REDIS_URL configurado usa una ventana fija atómica en Redis, compartida
entre workers/procesos. Sin REDIS_URL (o si Redis falla) usa un limitador en
memoria por proceso, válido para una sola instancia.
"""

from collections import deque
import logging
import threading
import time
from typing import Any, Optional

from fastapi import HTTPException, Request

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class FixedWindowLimiter:
    """Ventana deslizante simple, segura para hilos."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_seconds: int) -> Optional[int]:
        """Registra un intento y devuelve los segundos de espera si se excede."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                return retry_after
            bucket.append(now)
            if len(self._hits) > 10000:
                self._prune(cutoff)
        return None

    def _prune(self, cutoff: float) -> None:
        empty = [
            key
            for key, bucket in self._hits.items()
            if not bucket or bucket[-1] <= cutoff
        ]
        for key in empty:
            self._hits.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


LIMITER = FixedWindowLimiter()

_REDIS_FIXED_WINDOW_SCRIPT = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
local ttl = redis.call('TTL', KEYS[1])
return {current, ttl}
"""


class RedisFixedWindowLimiter:
    """Ventana fija atómica en Redis, compartida entre procesos."""

    def __init__(self, client: Any, key_prefix: str = "rate_limit"):
        self.client = client
        self.key_prefix = key_prefix

    def check(self, key: str, limit: int, window_seconds: int) -> Optional[int]:
        current, ttl = self.client.eval(
            _REDIS_FIXED_WINDOW_SCRIPT,
            1,
            f"{self.key_prefix}:{key}",
            window_seconds,
        )
        if int(current) > limit:
            return max(1, int(ttl) + 1)
        return None


_redis_limiter: Optional[RedisFixedWindowLimiter] = None
_redis_limiter_url: Optional[str] = None
_redis_lock = threading.Lock()


def _get_redis_limiter(url: str) -> RedisFixedWindowLimiter:
    global _redis_limiter, _redis_limiter_url
    with _redis_lock:
        if _redis_limiter is None or _redis_limiter_url != url:
            import redis

            client = redis.Redis.from_url(
                url,
                socket_connect_timeout=2,
                socket_timeout=2,
                decode_responses=True,
            )
            _redis_limiter = RedisFixedWindowLimiter(client)
            _redis_limiter_url = url
        return _redis_limiter


def _client_ip(request: Request, settings: Settings) -> str:
    if settings.TRUST_PROXY_HEADERS:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _check_limit(
    key: str, limit: int, window_seconds: int, settings: Settings
) -> Optional[int]:
    redis_url = getattr(settings, "REDIS_URL", "").strip()
    if redis_url:
        try:
            return _get_redis_limiter(redis_url).check(
                key, limit=limit, window_seconds=window_seconds
            )
        except Exception:
            logger.exception(
                "No se pudo usar Redis para el rate limit; se usará memoria local."
            )
    return LIMITER.check(key, limit=limit, window_seconds=window_seconds)


def rate_limit(scope: str, limit_setting: str, default_limit: int):
    """Dependencia de FastAPI que aplica un límite por IP y alcance."""

    def dependency(request: Request) -> None:
        settings = get_settings()
        if not settings.RATE_LIMIT_ENABLED:
            return
        limit = int(getattr(settings, limit_setting, default_limit))
        window = settings.RATE_LIMIT_WINDOW_SECONDS
        retry_after = _check_limit(
            f"{scope}:{_client_ip(request, settings)}",
            limit=limit,
            window_seconds=window,
            settings=settings,
        )
        if retry_after is not None:
            raise HTTPException(
                status_code=429,
                detail="Demasiadas solicitudes. Intenta de nuevo en unos segundos.",
                headers={"Retry-After": str(retry_after)},
            )

    return dependency
