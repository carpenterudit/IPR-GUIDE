"""Reusable Redis client lifecycle and connectivity checks (rate limiting belongs to M2)."""

from __future__ import annotations

import logging

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class RedisManager:
    """Manages an async Redis client with graceful degradation on failures."""

    def __init__(self) -> None:
        self._client: Redis | None = None

    @property
    def client(self) -> Redis | None:
        return self._client

    async def init(self, settings: Settings | None = None) -> None:
        """Initialize the Redis client and test connectivity without crashing startup."""
        cfg = settings or get_settings()
        try:
            self._client = Redis.from_url(
                cfg.redis_url,
                decode_responses=True,
                socket_connect_timeout=2.0,
                socket_timeout=2.0,
            )
            await self._client.ping()
            logger.info("Redis connection initialized successfully.")
        except (RedisError, OSError) as exc:
            logger.warning(
                "Redis unavailable during startup (%s); application will continue in degraded mode.",
                exc.__class__.__name__,
            )

    async def ping(self) -> tuple[bool, str]:
        """Verify Redis connectivity cleanly."""
        if self._client is None:
            return False, "uninitialized"
        try:
            ok = await self._client.ping()
            return (True, "connected") if ok else (False, "degraded")
        except (RedisError, OSError) as exc:
            logger.warning("Redis ping failed: %s", exc.__class__.__name__)
            return False, "unavailable"

    async def close(self) -> None:
        """Close the Redis connection pool during application shutdown."""
        if self._client is not None:
            try:
                await self._client.aclose()
                logger.info("Redis connection closed.")
            except (RedisError, OSError) as exc:
                logger.warning("Error closing Redis client: %s", exc.__class__.__name__)
            finally:
                self._client = None


redis_manager = RedisManager()
