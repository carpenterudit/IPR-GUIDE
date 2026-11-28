"""Sliding Window Rate Limiting (traffic-control algorithm, NOT authentication).

Primary backend: Redis 7 Sorted Sets (ZSET) with atomic Lua script and auto-expiring TTL.
Fallback backend: PostgreSQL `auth_rate_limit_events` table with advisory locking & row expiry.
"""

from __future__ import annotations

import logging
import math
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Request, Response, status
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.core.redis import redis_manager
from app.core.security import hash_rate_limit_account
from app.models.user import AuthRateLimitEvent

logger = logging.getLogger(__name__)

# Atomic Redis ZSET sliding-window Lua script.
# KEYS[1] = rate-limit ZSET key
# ARGV[1] = now_ms
# ARGV[2] = window_ms
# ARGV[3] = max_requests
# ARGV[4] = unique_member
# Returns: {allowed (0|1), remaining, retry_after_ms, reset_epoch_ms}
_REDIS_SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now_ms = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])
local max_req = tonumber(ARGV[3])
local member = ARGV[4]
local window_start = now_ms - window_ms

redis.call('ZREMRANGEBYSCORE', key, '-inf', window_start)
local current_count = redis.call('ZCARD', key)

if current_count >= max_req then
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry_after_ms = window_ms
    local reset_ms = now_ms + window_ms
    if oldest[2] ~= nil then
        local oldest_ms = tonumber(oldest[2])
        reset_ms = oldest_ms + window_ms
        retry_after_ms = math.max(1000, reset_ms - now_ms)
    end
    return {0, 0, retry_after_ms, reset_ms}
end

redis.call('ZADD', key, now_ms, member)
redis.call('PEXPIRE', key, window_ms)
local remaining = math.max(0, max_req - current_count - 1)
local reset_ms = now_ms + window_ms
return {1, remaining, 0, reset_ms}
"""


@dataclass(frozen=True)
class RateLimitRule:
    """Defines one sliding-window quota dimension (per-IP or per-account)."""

    scope_type: str  # "ip" | "account"
    limit: int
    window_seconds: int


@dataclass(frozen=True)
class RateLimitDecision:
    """Result of evaluating a single sliding-window rule."""

    allowed: bool
    limit: int
    remaining: int
    reset_epoch: int
    retry_after_seconds: int
    scope_type: str
    backend_used: str


def extract_client_ip(request: Request) -> str:
    """Extract client IP safely for rate-limit keys."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        first_ip = forwarded.split(",")[0].strip()
        if first_ip:
            return first_ip[:45]
    if request.client and request.client.host:
        return request.client.host[:45]
    return "unknown"


class RedisSlidingWindowBackend:
    """Distributed sliding-window rate limiter backed by Redis 7 Sorted Sets."""

    async def check_and_record(
        self,
        client: Redis,
        endpoint: str,
        scope_type: str,
        scope_key: str,
        limit: int,
        window_seconds: int,
        now_ms: int | None = None,
    ) -> RateLimitDecision:
        current_ms = now_ms if now_ms is not None else int(time.time() * 1000)
        window_ms = window_seconds * 1000
        redis_key = f"rl:auth:{endpoint}:{scope_type}:{scope_key}"
        member = f"{current_ms}:{uuid.uuid4().hex}"

        result = await client.eval(
            _REDIS_SLIDING_WINDOW_LUA,
            1,
            redis_key,
            str(current_ms),
            str(window_ms),
            str(limit),
            member,
        )
        allowed = int(result[0]) == 1
        remaining = int(result[1])
        retry_after_ms = int(result[2])
        reset_ms = int(result[3])

        retry_after_seconds = (
            0 if allowed else max(1, math.ceil(retry_after_ms / 1000))
        )
        return RateLimitDecision(
            allowed=allowed,
            limit=limit,
            remaining=remaining,
            reset_epoch=math.ceil(reset_ms / 1000),
            retry_after_seconds=retry_after_seconds,
            scope_type=scope_type,
            backend_used="redis",
        )


class PostgresSlidingWindowBackend:
    """Transactional sliding-window rate limiter backed by PostgreSQL `auth_rate_limit_events`."""

    def check_and_record(
        self,
        db: Session,
        endpoint: str,
        scope_type: str,
        scope_key: str,
        limit: int,
        window_seconds: int,
        now_utc: datetime | None = None,
    ) -> RateLimitDecision:
        current_utc = now_utc or datetime.now(timezone.utc)
        window_delta = timedelta(seconds=window_seconds)
        window_start = current_utc - window_delta

        # Serialize concurrent checks for the same key on PostgreSQL
        dialect_name = db.bind.dialect.name if db.bind is not None else ""
        if dialect_name == "postgresql":
            lock_key = f"rl:{endpoint}:{scope_type}:{scope_key}"
            db.execute(
                text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
                {"lock_key": lock_key},
            )

        # Automatically purge expired records for this key (and stale expired rows)
        db.execute(
            delete(AuthRateLimitEvent).where(
                AuthRateLimitEvent.endpoint == endpoint,
                AuthRateLimitEvent.scope_type == scope_type,
                AuthRateLimitEvent.scope_key == scope_key,
                (AuthRateLimitEvent.expires_at <= current_utc)
                | (AuthRateLimitEvent.created_at <= window_start),
            )
        )

        count_stmt = select(func.count(AuthRateLimitEvent.event_id)).where(
            AuthRateLimitEvent.endpoint == endpoint,
            AuthRateLimitEvent.scope_type == scope_type,
            AuthRateLimitEvent.scope_key == scope_key,
            AuthRateLimitEvent.created_at > window_start,
        )
        current_count = int(db.execute(count_stmt).scalar_one() or 0)

        if current_count >= limit:
            oldest_stmt = (
                select(AuthRateLimitEvent.created_at)
                .where(
                    AuthRateLimitEvent.endpoint == endpoint,
                    AuthRateLimitEvent.scope_type == scope_type,
                    AuthRateLimitEvent.scope_key == scope_key,
                    AuthRateLimitEvent.created_at > window_start,
                )
                .order_by(AuthRateLimitEvent.created_at.asc())
                .limit(1)
            )
            oldest_created_at = db.execute(oldest_stmt).scalar_one_or_none()
            if oldest_created_at is not None:
                if oldest_created_at.tzinfo is None:
                    oldest_created_at = oldest_created_at.replace(tzinfo=timezone.utc)
                reset_dt = oldest_created_at + window_delta
                retry_seconds = max(
                    1, math.ceil((reset_dt - current_utc).total_seconds())
                )
            else:
                reset_dt = current_utc + window_delta
                retry_seconds = window_seconds

            db.commit()
            return RateLimitDecision(
                allowed=False,
                limit=limit,
                remaining=0,
                reset_epoch=int(reset_dt.timestamp()),
                retry_after_seconds=retry_seconds,
                scope_type=scope_type,
                backend_used="postgres",
            )

        expires_at = current_utc + window_delta
        event = AuthRateLimitEvent(
            scope_type=scope_type,
            scope_key=scope_key,
            endpoint=endpoint,
            created_at=current_utc,
            expires_at=expires_at,
        )
        db.add(event)
        db.commit()

        remaining = max(0, limit - current_count - 1)
        return RateLimitDecision(
            allowed=True,
            limit=limit,
            remaining=remaining,
            reset_epoch=int(expires_at.timestamp()),
            retry_after_seconds=0,
            scope_type=scope_type,
            backend_used="postgres",
        )


class SlidingWindowRateLimiter:
    """Coordinates Redis primary + PostgreSQL fallback sliding-window rate limits."""

    def __init__(
        self,
        redis_backend: RedisSlidingWindowBackend | None = None,
        postgres_backend: PostgresSlidingWindowBackend | None = None,
    ) -> None:
        self.redis_backend = redis_backend or RedisSlidingWindowBackend()
        self.postgres_backend = postgres_backend or PostgresSlidingWindowBackend()

    async def _evaluate_rule(
        self,
        db: Session,
        settings: Settings,
        endpoint: str,
        rule: RateLimitRule,
        scope_key: str,
    ) -> RateLimitDecision:
        if settings.rate_limit_backend == "redis" and redis_manager.client is not None:
            try:
                return await self.redis_backend.check_and_record(
                    client=redis_manager.client,
                    endpoint=endpoint,
                    scope_type=rule.scope_type,
                    scope_key=scope_key,
                    limit=rule.limit,
                    window_seconds=rule.window_seconds,
                )
            except (RedisError, OSError) as exc:
                logger.warning(
                    "Redis rate limiter failed (%s); falling back to PostgreSQL.",
                    exc.__class__.__name__,
                )

        return self.postgres_backend.check_and_record(
            db=db,
            endpoint=endpoint,
            scope_type=rule.scope_type,
            scope_key=scope_key,
            limit=rule.limit,
            window_seconds=rule.window_seconds,
        )

    async def enforce(
        self,
        request: Request,
        response: Response,
        db: Session,
        endpoint: str,
        rules: list[RateLimitRule],
        account_email: str | None = None,
        settings: Settings | None = None,
    ) -> list[RateLimitDecision]:
        """Enforce all configured sliding-window rules; raises 429 on breach."""
        cfg = settings or get_settings()
        client_ip = extract_client_ip(request)
        account_key = (
            hash_rate_limit_account(account_email) if account_email else None
        )

        decisions: list[RateLimitDecision] = []
        for rule in rules:
            if rule.scope_type == "ip":
                scope_key = client_ip
            elif rule.scope_type == "account":
                if not account_key:
                    continue
                scope_key = account_key
            else:
                continue

            decision = await self._evaluate_rule(
                db=db,
                settings=cfg,
                endpoint=endpoint,
                rule=rule,
                scope_key=scope_key,
            )
            decisions.append(decision)

            if not decision.allowed:
                headers = {
                    "Retry-After": str(decision.retry_after_seconds),
                    "X-RateLimit-Limit": str(decision.limit),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(decision.reset_epoch),
                }
                raise AppException(
                    code="RATE_LIMIT_EXCEEDED",
                    message="Too many authentication attempts. Please try again later.",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    details={
                        "retry_after_seconds": decision.retry_after_seconds,
                        "scope": decision.scope_type,
                        "endpoint": endpoint,
                    },
                    headers=headers,
                )

        if decisions:
            tightest = min(decisions, key=lambda item: item.remaining)
            rl_headers = {
                "X-RateLimit-Limit": str(tightest.limit),
                "X-RateLimit-Remaining": str(tightest.remaining),
                "X-RateLimit-Reset": str(tightest.reset_epoch),
            }
            for k, v in rl_headers.items():
                response.headers[k] = v
            if hasattr(request, "state"):
                request.state.rate_limit_headers = rl_headers

        return decisions


rate_limiter = SlidingWindowRateLimiter()
