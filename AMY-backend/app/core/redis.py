"""Shared async Redis client (only used when REDIS_URL is set)."""

from redis.asyncio import Redis

from app.core.config import get_settings

_client: Redis | None = None


def get_redis() -> Redis:
    global _client
    if _client is None:
        url = get_settings().redis_url
        if not url:
            raise RuntimeError("REDIS_URL is not configured.")
        _client = Redis.from_url(url, decode_responses=True)
    return _client


def set_redis(client: Redis | None) -> None:
    """Inject a client (tests use fakeredis)."""

    global _client
    _client = client


async def close_redis() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
    _client = None
