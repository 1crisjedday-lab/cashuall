from app.core.rate_limit import FixedWindowLimiter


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
