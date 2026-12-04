"""Limitador de tasa en memoria para endpoints sensibles.

Pensado para despliegues de una sola instancia o como primera barrera.
En un entorno con varios workers/procesos se debe respaldar con Redis
(u otro almacén compartido) para que el límite sea global.
"""

from collections import deque
import threading
import time

from fastapi import HTTPException, Request

from app.core.config import get_settings


class FixedWindowLimiter:
    """Ventana deslizante simple, segura para hilos."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_seconds: int) -> int | None:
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


def _client_ip(request: Request) -> str:
    settings = get_settings()
    if settings.TRUST_PROXY_HEADERS:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def rate_limit(scope: str, limit_setting: str, default_limit: int):
    """Dependencia de FastAPI que aplica un límite por IP y alcance."""

    def dependency(request: Request) -> None:
        settings = get_settings()
        if not settings.RATE_LIMIT_ENABLED:
            return
        limit = int(getattr(settings, limit_setting, default_limit))
        window = settings.RATE_LIMIT_WINDOW_SECONDS
        retry_after = LIMITER.check(
            f"{scope}:{_client_ip(request)}",
            limit=limit,
            window_seconds=window,
        )
        if retry_after is not None:
            raise HTTPException(
                status_code=429,
                detail="Demasiadas solicitudes. Intenta de nuevo en unos segundos.",
                headers={"Retry-After": str(retry_after)},
            )

    return dependency
