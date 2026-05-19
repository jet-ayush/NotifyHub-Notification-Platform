from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.redis_queue import NotificationQueue, get_redis
from app.repository import NotificationRepository
from app.schemas import (
    NotificationAttemptRead,
    NotificationCreate,
    NotificationRead,
    NotificationStatus,
    utc_now,
)


app = FastAPI(
    title="Notification System",
    description="A production-style notification service built with FastAPI.",
    version="0.1.0",
)

app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/", include_in_schema=False)
async def dashboard() -> FileResponse:
    return FileResponse("app/static/index.html")


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/notifications",
    response_model=NotificationRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_notification(
    payload: NotificationCreate,
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(get_redis),
) -> NotificationRead:
    repository = NotificationRepository(session)
    notification = await repository.create(payload)

    if notification.run_at > utc_now():
        scheduled_notification = await repository.mark_scheduled(notification.id)
        if scheduled_notification is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Notification not found",
            )
        return scheduled_notification

    queue = NotificationQueue(redis)
    await queue.enqueue(notification.id, notification.priority)

    queued_notification = await repository.mark_queued(notification.id)
    if queued_notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )
    return queued_notification


@app.get("/notifications", response_model=list[NotificationRead])
async def list_notifications(
    session: AsyncSession = Depends(get_session),
) -> list[NotificationRead]:
    repository = NotificationRepository(session)
    return await repository.list_all()


@app.get("/notifications/{notification_id}", response_model=NotificationRead)
async def get_notification(
    notification_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> NotificationRead:
    repository = NotificationRepository(session)
    notification = await repository.get(notification_id)
    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )
    return notification


@app.get(
    "/notifications/{notification_id}/attempts",
    response_model=list[NotificationAttemptRead],
)
async def list_notification_attempts(
    notification_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> list[NotificationAttemptRead]:
    repository = NotificationRepository(session)
    notification = await repository.get(notification_id)
    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )
    return await repository.list_attempts(notification_id)


@app.post("/notifications/{notification_id}/cancel", response_model=NotificationRead)
async def cancel_notification(
    notification_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> NotificationRead:
    repository = NotificationRepository(session)
    notification = await repository.cancel(notification_id)
    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )
    if notification.status in {NotificationStatus.sent, NotificationStatus.dead}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Notification cannot be cancelled from {notification.status} status",
        )
    return notification


@app.post("/notifications/{notification_id}/retry", response_model=NotificationRead)
async def retry_notification(
    notification_id: UUID,
    session: AsyncSession = Depends(get_session),
    redis: Redis = Depends(get_redis),
) -> NotificationRead:
    repository = NotificationRepository(session)
    notification = await repository.retry(notification_id)
    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )
    if notification.status != NotificationStatus.queued:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Notification cannot be retried from {notification.status} status",
        )

    queue = NotificationQueue(redis)
    await queue.enqueue(notification.id, notification.priority)
    return notification
