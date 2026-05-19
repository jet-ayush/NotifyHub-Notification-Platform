from collections.abc import AsyncIterator
from uuid import UUID

from redis.asyncio import Redis

from app.config import settings


def queue_key(priority: int) -> str:
    return f"notifications:priority:{priority}"


def priority_keys() -> list[str]:
    return [queue_key(priority) for priority in range(1, 10)]


class NotificationQueue:
    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    async def enqueue(self, notification_id: UUID, priority: int) -> None:
        await self.redis.rpush(queue_key(priority), str(notification_id))

    async def dequeue(self, timeout_seconds: int = 5) -> str | None:
        result = await self.redis.blpop(priority_keys(), timeout=timeout_seconds)
        if result is None:
            return None

        _, notification_id = result
        return notification_id


# aysnc generator to provide a Redis connection to FastAPI endpoints , fastapi 
# will automatically close the connection after the request is processed
async def get_redis() -> AsyncIterator[Redis]:
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        yield redis
    finally:
        await redis.aclose()
