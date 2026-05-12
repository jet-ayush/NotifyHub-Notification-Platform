from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import create_tables, get_session
from app.repository import NotificationRepository
from app.schemas import NotificationCreate, NotificationRead



# on startup, create tables if they don't exist 
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    await create_tables()
    yield


app = FastAPI(
    title="Notification System",
    description="A production-style notification service built with FastAPI.",
    version="0.1.0",
    lifespan=lifespan,
)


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
) -> NotificationRead:
    repository = NotificationRepository(session)
    return await repository.create(payload)


@app.get("/notifications", response_model=list[NotificationRead])
async def list_notifications(
    session: AsyncSession = Depends(get_session),
) -> list[NotificationRead]:
    repository = NotificationRepository(session)
    return await repository.list()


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
