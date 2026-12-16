from types import SimpleNamespace

from app.core import rate_limit as rate_limit_module
from app.core.rate_limit import FixedWindowLimiter, RedisFixedWindowLimiter
from tests.conftest import register_business_user


def test_fixed_window_limiter_blocks_after_limit():
    limiter = FixedWindowLimiter()

    assert limiter.check("ip:1", limit=2, window_seconds=60) is None
    assert limiter.check("ip:1", limit=2, window_seconds=60) is None

    retry_after = limiter.check("ip:1", limit=2, window_seconds=60)
    assert retry_after is not None
    assert retry_after >= 1


def test_fixed_window_limiter_is_isolated_by_key():
    limiter = FixedWindowLimiter()

    assert limiter.check("ip:1", limit=1, window_seconds=60) is None
    assert limiter.check("ip:1", limit=1, window_seconds=60) is not None
    assert limiter.check("ip:2", limit=1, window_seconds=60) is None


def test_login_rate_limit_returns_retry_after(client, monkeypatch):
    register_business_user(client, "ratelimit@bodega.pe", "Bodega Rate Limit")

    fake_settings = SimpleNamespace(
        RATE_LIMIT_ENABLED=True,
        RATE_LIMIT_WINDOW_SECONDS=60,
        RATE_LIMIT_LOGIN_MAX_ATTEMPTS=1,
        RATE_LIMIT_REGISTER_MAX_ATTEMPTS=100,
        TRUST_PROXY_HEADERS=False,
    )
    monkeypatch.setattr(rate_limit_module, "get_settings", lambda: fake_settings)
    rate_limit_module.LIMITER.reset()

    payload = {"email": "ratelimit@bodega.pe", "password": "ClaveSegura123!"}
    first = client.post("/api/v1/auth/login", json=payload)
    assert first.status_code == 200, first.text

    blocked = client.post("/api/v1/auth/login", json=payload)
    assert blocked.status_code == 429
    assert blocked.headers.get("Retry-After")

    rate_limit_module.LIMITER.reset()


class _FakeRedis:
    def __init__(self):
        self.counts = {}
        self.ttls = {}

    def eval(self, script, num_keys, key, window_seconds):
        assert num_keys == 1
        self.counts[key] = self.counts.get(key, 0) + 1
        if self.counts[key] == 1:
            self.ttls[key] = int(window_seconds)
        return [self.counts[key], self.ttls[key]]


class _FakeRedisLimiter:
    def __init__(self):
        self.calls = []
        self.blocked = False

    def check(self, key, limit, window_seconds):
        self.calls.append((key, limit, window_seconds))
        return 30 if self.blocked else None


def test_redis_fixed_window_limiter_blocks_after_limit():
    fake_redis = _FakeRedis()
    limiter = RedisFixedWindowLimiter(fake_redis)

    assert limiter.check("login:ip:1", limit=2, window_seconds=60) is None
    assert limiter.check("login:ip:1", limit=2, window_seconds=60) is None
    retry_after = limiter.check("login:ip:1", limit=2, window_seconds=60)
    assert retry_after is not None
    assert retry_after >= 1
    assert fake_redis.counts["rate_limit:login:ip:1"] == 3

    assert limiter.check("login:ip:2", limit=1, window_seconds=60) is None


def test_rate_limit_uses_redis_when_configured(client, monkeypatch):
    register_business_user(client, "redis@bodega.pe", "Bodega Redis")
    fake_limiter = _FakeRedisLimiter()
    fake_settings = SimpleNamespace(
        RATE_LIMIT_ENABLED=True,
        RATE_LIMIT_WINDOW_SECONDS=60,
        RATE_LIMIT_LOGIN_MAX_ATTEMPTS=1,
        RATE_LIMIT_REGISTER_MAX_ATTEMPTS=100,
        TRUST_PROXY_HEADERS=False,
        REDIS_URL="redis://localhost:6379/0",
    )
    monkeypatch.setattr(rate_limit_module, "get_settings", lambda: fake_settings)
    monkeypatch.setattr(
        rate_limit_module, "_get_redis_limiter", lambda url: fake_limiter
    )

    payload = {"email": "redis@bodega.pe", "password": "ClaveSegura123!"}
    first = client.post("/api/v1/auth/login", json=payload)
    assert first.status_code == 200, first.text
    assert fake_limiter.calls
    assert fake_limiter.calls[0][1] == 1

    fake_limiter.blocked = True
    blocked = client.post("/api/v1/auth/login", json=payload)
    assert blocked.status_code == 429
    assert blocked.headers.get("Retry-After") == "30"

    rate_limit_module.LIMITER.reset()


def test_rate_limit_falls_back_to_memory_when_redis_fails(client, monkeypatch):
    register_business_user(client, "fallback@bodega.pe", "Bodega Fallback")
    fake_settings = SimpleNamespace(
        RATE_LIMIT_ENABLED=True,
        RATE_LIMIT_WINDOW_SECONDS=60,
        RATE_LIMIT_LOGIN_MAX_ATTEMPTS=1,
        RATE_LIMIT_REGISTER_MAX_ATTEMPTS=100,
        TRUST_PROXY_HEADERS=False,
        REDIS_URL="redis://localhost:6379/0",
    )
    monkeypatch.setattr(rate_limit_module, "get_settings", lambda: fake_settings)

    class _BrokenRedisLimiter:
        def check(self, key, limit, window_seconds):
            raise ConnectionError("Redis caído")

    monkeypatch.setattr(
        rate_limit_module, "_get_redis_limiter", lambda url: _BrokenRedisLimiter()
    )
    rate_limit_module.LIMITER.reset()

    try:
        payload = {"email": "fallback@bodega.pe", "password": "ClaveSegura123!"}
        first = client.post("/api/v1/auth/login", json=payload)
        assert first.status_code == 200, first.text

        blocked = client.post("/api/v1/auth/login", json=payload)
        assert blocked.status_code == 429
    finally:
        rate_limit_module.LIMITER.reset()
