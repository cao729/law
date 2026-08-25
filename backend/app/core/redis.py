"""Redis client management for caching, sessions, locks, and rate limiting."""
import redis.asyncio as aioredis

from app.config import get_settings

settings = get_settings()

redis_client = aioredis.from_url(
    settings.REDIS_URL,
    encoding="utf-8",
    decode_responses=True,
)


async def get_redis():
    """FastAPI dependency for Redis client."""
    return redis_client
