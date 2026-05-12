from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notification
from app.schemas import NotificationCreate, NotificationRead, NotificationStatus


class NotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, payload: NotificationCreate) -> NotificationRead:
        notification = Notification(
            id=str(uuid4()),
            channel=payload.channel,
            recipient=payload.recipient,
            subject=payload.subject,
            body=payload.body,
            metadata_=payload.metadata,
            status=NotificationStatus.accepted,
        )
        self.session.add(notification)
        await self.session.commit()
        await self.session.refresh(notification)
        return self._to_schema(notification)

    async def list(self) -> list[NotificationRead]:
        result = await self.session.execute(
            select(Notification).order_by(Notification.created_at.desc())
        )
        return [
            self._to_schema(notification)
            for notification in result.scalars().all()
        ]

    async def get(self, notification_id: UUID) -> NotificationRead | None:
        notification = await self.session.get(Notification, str(notification_id))
        if notification is None:
            return None
        return self._to_schema(notification)

    def _to_schema(self, notification: Notification) -> NotificationRead:
        return NotificationRead(
            id=UUID(notification.id),
            channel=notification.channel,
            recipient=notification.recipient,
            subject=notification.subject,
            body=notification.body,
            metadata=notification.metadata_,
            status=notification.status,
            created_at=notification.created_at,
        )
