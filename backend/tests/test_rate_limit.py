from types import SimpleNamespace

from app.core import rate_limit as rate_limit_module
from app.core.rate_limit import FixedWindowLimiter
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
