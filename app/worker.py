import asyncio
import logging
from datetime import timedelta
from uuid import UUID

from redis.asyncio import Redis

from app.backoff import exponential_backoff_seconds
from app.config import settings
from app.database import SessionLocal
from app.handlers import send_notification
from app.redis_queue import NotificationQueue
from app.repository import NotificationRepository
from app.schemas import utc_now

logger = logging.getLogger(__name__)


async def process_next_notification(queue: NotificationQueue) -> bool:
    notification_id = await queue.dequeue()
    if notification_id is None:
        return False

    try:
        parsed_notification_id = UUID(notification_id)
    except ValueError:
        logger.warning(
            "skipping invalid notification id from redis: %s",
            notification_id,
        )
        return True

    async with SessionLocal() as session:
        repository = NotificationRepository(session)
        notification = await repository.mark_processing(parsed_notification_id)
        if notification is None:
            logger.info(
                "skipping notification that is missing or not queueable: %s",
                notification_id,
            )
            return True

        attempt = await repository.create_attempt(
            notification.id,
            notification.attempt_count,
        )

        try:
            await send_notification(notification)
        except Exception as exc:
            retry_at = notification.run_at
            if notification.attempt_count < notification.max_attempts:
                retry_delay = exponential_backoff_seconds(notification.attempt_count)
                retry_at = utc_now() + timedelta(seconds=retry_delay)

            failed_notification = await repository.mark_failed(
                notification.id,
                str(exc),
                retry_at,
                attempt.id,
            )
            logger.warning(
                "notification failed: id=%s status=%s error=%s",
                notification.id,
                failed_notification.status if failed_notification else "missing",
                exc,
            )
            return True

        await repository.mark_sent(notification.id, attempt.id)
        return True


async def run_worker() -> None:
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    queue = NotificationQueue(redis)

    try:
        while True:
            await process_next_notification(queue)
    finally:
        await redis.aclose()


if __name__ == "__main__":
    asyncio.run(run_worker())
