"""Tests for Redis client graceful failure handling and live connectivity."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from redis.exceptions import RedisError

from app.core.redis import RedisManager


@pytest.mark.asyncio
async def test_redis_ping_when_uninitialized() -> None:
    mgr = RedisManager()
    ok, state = await mgr.ping()
    assert ok is False
    assert state == "uninitialized"


@pytest.mark.asyncio
async def test_redis_ping_handles_connection_error_gracefully() -> None:
    mgr = RedisManager()
    mock_client = AsyncMock()
    mock_client.ping.side_effect = RedisError("Connection refused")
    mgr._client = mock_client

    ok, state = await mgr.ping()
    assert ok is False
    assert state == "unavailable"


@pytest.mark.asyncio
async def test_redis_close_handles_clean_shutdown() -> None:
    mgr = RedisManager()
    mock_client = AsyncMock()
    mgr._client = mock_client

    await mgr.close()
    mock_client.aclose.assert_awaited_once()
    assert mgr.client is None
