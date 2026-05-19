import asyncio

from redis.asyncio import Redis

from app.config import settings
from app.database import SessionLocal
from app.redis_queue import NotificationQueue
from app.repository import NotificationRepository


async def enqueue_due_notifications(queue: NotificationQueue) -> int:
    async with SessionLocal() as session:
        repository = NotificationRepository(session)
        notifications = await repository.list_due_scheduled()

        for notification in notifications:
            await queue.enqueue(notification.id, notification.priority)
            await repository.mark_queued(notification.id)

        return len(notifications)


async def run_scheduler(interval_seconds: int = 5) -> None:
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    queue = NotificationQueue(redis)

    try:
        while True:
            await enqueue_due_notifications(queue)
            await asyncio.sleep(interval_seconds)
    finally:
        await redis.aclose()


if __name__ == "__main__":
    asyncio.run(run_scheduler())
