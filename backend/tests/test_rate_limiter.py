"""Unit tests for Sliding Window Rate Limiting (Redis ZSET logic + PostgreSQL fallback)."""

from __future__ import annotations

import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import Response
from redis.exceptions import RedisError

from app.core.config import Settings
from app.core.exceptions import AppException
from app.services.rate_limiter import (
    PostgresSlidingWindowBackend,
    RateLimitRule,
    RedisSlidingWindowBackend,
    SlidingWindowRateLimiter,
)


class _InMemoryRedisZSetClient:
    """Minimal in-memory Sorted Set simulator matching Redis Lua ZSET script semantics."""

    def __init__(self) -> None:
        self.sets: dict[str, list[tuple[str, float]]] = {}

    async def eval(
        self,
        _script: str,
        _numkeys: int,
        key: str,
        now_ms_str: str,
        window_ms_str: str,
        max_req_str: str,
        member: str,
    ) -> list[int]:
        now_ms = int(now_ms_str)
        window_ms = int(window_ms_str)
        max_req = int(max_req_str)
        cutoff = now_ms - window_ms

        items = [
            (m, s) for (m, s) in self.sets.get(key, []) if s > cutoff
        ]
        items.sort(key=lambda pair: pair[1])
        self.sets[key] = items

        if len(items) >= max_req:
            oldest_ms = int(items[0][1])
            reset_ms = oldest_ms + window_ms
            retry_ms = max(1000, reset_ms - now_ms)
            return [0, 0, retry_ms, reset_ms]

        items.append((member, float(now_ms)))
        self.sets[key] = items
        remaining = max(0, max_req - len(items))
        return [1, remaining, 0, now_ms + window_ms]


def _fake_request(ip: str = "203.0.113.10") -> SimpleNamespace:
    return SimpleNamespace(
        headers={},
        client=SimpleNamespace(host=ip),
    )


@pytest.mark.asyncio
async def test_redis_sliding_window_allows_then_blocks_with_retry_after_and_expires() -> None:
    client = _InMemoryRedisZSetClient()
    backend = RedisSlidingWindowBackend()

    t0 = 1_700_000_000_000
    d1 = await backend.check_and_record(client, "auth_login", "ip", "1.2.3.4", 2, 60, now_ms=t0)
    d2 = await backend.check_and_record(client, "auth_login", "ip", "1.2.3.4", 2, 60, now_ms=t0 + 5_000)
    d3 = await backend.check_and_record(client, "auth_login", "ip", "1.2.3.4", 2, 60, now_ms=t0 + 10_000)

    assert d1.allowed is True and d1.remaining == 1
    assert d2.allowed is True and d2.remaining == 0
    assert d3.allowed is False and d3.remaining == 0
    assert d3.retry_after_seconds == 50  # (t0 + 60s) - (t0 + 10s)

    # After rolling window passes t0 + 60s, oldest timestamp drops and request succeeds
    d4 = await backend.check_and_record(client, "auth_login", "ip", "1.2.3.4", 2, 60, now_ms=t0 + 61_000)
    assert d4.allowed is True
    assert d4.remaining == 0


@pytest.mark.asyncio
async def test_rate_limiter_enforces_per_ip_and_per_account_independently() -> None:
    redis_client = _InMemoryRedisZSetClient()
    limiter = SlidingWindowRateLimiter()
    cfg = Settings(rate_limit_backend="redis")
    rules = [
        RateLimitRule(scope_type="ip", limit=10, window_seconds=60),
        RateLimitRule(scope_type="account", limit=2, window_seconds=300),
    ]

    with patch("app.services.rate_limiter.redis_manager") as mock_mgr:
        mock_mgr.client = redis_client
        # Same account from two different IPs hits per-account limit of 2
        await limiter.enforce(_fake_request("10.0.0.1"), Response(), MagicMock(), "auth_login", rules, "user@example.com", cfg)
        resp = Response()
        await limiter.enforce(_fake_request("10.0.0.2"), resp, MagicMock(), "auth_login", rules, "user@example.com", cfg)
        assert resp.headers["X-RateLimit-Limit"] == "2"
        assert resp.headers["X-RateLimit-Remaining"] == "0"

        with pytest.raises(AppException) as exc:
            await limiter.enforce(_fake_request("10.0.0.3"), Response(), MagicMock(), "auth_login", rules, "user@example.com", cfg)

        assert exc.value.status_code == 429
        assert exc.value.code == "RATE_LIMIT_EXCEEDED"
        assert int(exc.value.headers["Retry-After"]) >= 1
        assert exc.value.headers["X-RateLimit-Remaining"] == "0"


@pytest.mark.asyncio
async def test_rate_limiter_falls_back_to_postgres_when_redis_unavailable() -> None:
    limiter = SlidingWindowRateLimiter()
    cfg = Settings(rate_limit_backend="redis")
    rules = [RateLimitRule(scope_type="ip", limit=1, window_seconds=60)]

    failing_redis = AsyncMock()
    failing_redis.eval.side_effect = RedisError("Redis down")

    with (
        patch("app.services.rate_limiter.redis_manager") as mock_mgr,
        patch.object(
            PostgresSlidingWindowBackend,
            "check_and_record",
            return_value=MagicMock(
                allowed=False,
                limit=1,
                remaining=0,
                reset_epoch=int(time.time()) + 30,
                retry_after_seconds=30,
                scope_type="ip",
                backend_used="postgres",
            ),
        ) as pg_mock,
    ):
        mock_mgr.client = failing_redis
        with pytest.raises(AppException) as exc:
            await limiter.enforce(_fake_request(), Response(), MagicMock(), "auth_login", rules, None, cfg)

        pg_mock.assert_called_once()
        assert exc.value.status_code == 429
        assert exc.value.headers["Retry-After"] == "30"
