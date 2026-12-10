"""
Fixed-window rate limiting.

Uses Redis when configured (limits shared by every API instance),
otherwise process memory (fine for a single instance / development).
"""

import time
from collections import defaultdict

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import RateLimitError


class _MemoryWindow:
    def __init__(self) -> None:
        self._hits: dict[str, tuple[int, int]] = defaultdict(lambda: (0, 0))

    async def hit(self, key: str, window_seconds: int) -> int:
        window = int(time.time() // window_seconds)
        current_window, count = self._hits[key]
        count = count + 1 if current_window == window else 1
        self._hits[key] = (window, count)
        if len(self._hits) > 50_000:  # keep memory bounded
            self._hits.clear()
        return count


_memory = _MemoryWindow()


async def _redis_hit(key: str, window_seconds: int) -> int:
    from app.core.redis import get_redis

    redis = get_redis()
    window = int(time.time() // window_seconds)
    redis_key = f"amy:rl:{key}:{window}"
    count = await redis.incr(redis_key)
    if count == 1:
        await redis.expire(redis_key, window_seconds + 5)
    return int(count)


async def check(key: str, limit: int, window_seconds: int = 60) -> None:
    settings = get_settings()
    if not settings.rate_limit_enabled or limit <= 0:
        return
    if settings.redis_url:
        count = await _redis_hit(key, window_seconds)
    else:
        count = await _memory.hit(key, window_seconds)
    if count > limit:
        raise RateLimitError(
            "RATE_LIMITED",
            "Too many requests. Please wait a minute and try again.",
            429,
        )


def client_ip(request: Request) -> str:
    # Behind the bundled nginx the real address is in X-Forwarded-For.
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def reset_memory_limits() -> None:
    """Test helper."""

    _memory._hits.clear()
