from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Notification, NotificationAttempt
from app.schemas import NotificationAttemptRead
from app.schemas import NotificationCreate
from app.schemas import NotificationRead
from app.schemas import NotificationStatus
from app.schemas import utc_now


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
            priority=payload.priority,
            max_attempts=payload.max_attempts,
            metadata_=payload.metadata,
            status=NotificationStatus.accepted,
            run_at=payload.scheduled_time(),
        )
        self.session.add(notification)
        await self.session.commit()
        await self.session.refresh(notification)
        return self._to_schema(notification)

    async def create_attempt(
        self,
        notification_id: UUID,
        attempt_number: int,
    ) -> NotificationAttemptRead:
        attempt = NotificationAttempt(
            id=str(uuid4()),
            notification_id=str(notification_id),
            attempt_number=attempt_number,
            status="processing",
        )
        self.session.add(attempt)
        await self.session.commit()
        await self.session.refresh(attempt)
        return self._attempt_to_schema(attempt)

    async def mark_queued(self, notification_id: UUID) -> NotificationRead | None:
        notification = await self.session.get(Notification, str(notification_id))
        if notification is None:
            return None

        if notification.status == NotificationStatus.cancelled:
            return self._to_schema(notification)

        notification.status = NotificationStatus.queued
        await self.session.commit()
        await self.session.refresh(notification)
        return self._to_schema(notification)

    async def mark_scheduled(self, notification_id: UUID) -> NotificationRead | None:
        notification = await self.session.get(Notification, str(notification_id))
        if notification is None:
            return None

        notification.status = NotificationStatus.scheduled
        await self.session.commit()
        await self.session.refresh(notification)
        return self._to_schema(notification)

    async def mark_processing(self, notification_id: UUID) -> NotificationRead | None:
        notification = await self.session.get(Notification, str(notification_id))
        if notification is None:
            return None

        if notification.status not in {
            NotificationStatus.queued,
            NotificationStatus.failed,
        }:
            return None

        notification.status = NotificationStatus.processing
        notification.attempt_count += 1
        await self.session.commit()
        await self.session.refresh(notification)
        return self._to_schema(notification)

    async def mark_sent(
        self,
        notification_id: UUID,
        attempt_id: UUID | None = None,
    ) -> NotificationRead | None:
        notification = await self.session.get(Notification, str(notification_id))
        if notification is None:
            return None

        notification.status = NotificationStatus.sent
        notification.last_error = None
        if attempt_id is not None:
            attempt = await self.session.get(NotificationAttempt, str(attempt_id))
            if attempt is not None:
                attempt.status = "sent"
                attempt.finished_at = utc_now()
        await self.session.commit()
        await self.session.refresh(notification)
        return self._to_schema(notification)

    async def mark_failed(
        self,
        notification_id: UUID,
        error_message: str,
        retry_at: datetime,
        attempt_id: UUID | None = None,
    ) -> NotificationRead | None:
        notification = await self.session.get(Notification, str(notification_id))
        if notification is None:
            return None

        notification.last_error = error_message[:1000]
        if notification.attempt_count >= notification.max_attempts:
            notification.status = NotificationStatus.dead
        else:
            notification.status = NotificationStatus.failed
            notification.run_at = retry_at
        if attempt_id is not None:
            attempt = await self.session.get(NotificationAttempt, str(attempt_id))
            if attempt is not None:
                attempt.status = "failed"
                attempt.error_message = error_message[:1000]
                attempt.finished_at = utc_now()
        await self.session.commit()
        await self.session.refresh(notification)
        return self._to_schema(notification)

    async def cancel(self, notification_id: UUID) -> NotificationRead | None:
        notification = await self.session.get(Notification, str(notification_id))
        if notification is None:
            return None

        if notification.status in {
            NotificationStatus.sent,
            NotificationStatus.dead,
            NotificationStatus.cancelled,
        }:
            return self._to_schema(notification)

        notification.status = NotificationStatus.cancelled
        await self.session.commit()
        await self.session.refresh(notification)
        return self._to_schema(notification)

    async def retry(self, notification_id: UUID) -> NotificationRead | None:
        notification = await self.session.get(Notification, str(notification_id))
        if notification is None:
            return None

        if notification.status not in {
            NotificationStatus.failed,
            NotificationStatus.dead,
            NotificationStatus.cancelled,
        }:
            return self._to_schema(notification)

        was_dead = notification.status == NotificationStatus.dead
        notification.status = NotificationStatus.queued
        notification.last_error = None
        notification.run_at = utc_now()
        if was_dead:
            notification.attempt_count = 0
        await self.session.commit()
        await self.session.refresh(notification)
        return self._to_schema(notification)

    async def list_all(self) -> list[NotificationRead]:
        result = await self.session.execute(
            select(Notification).order_by(Notification.created_at.desc())
        )
        return [
            self._to_schema(notification)
            for notification in result.scalars().all()
        ]

    async def list_due_scheduled(self, limit: int = 100) -> list[NotificationRead]:
        result = await self.session.execute(
            select(Notification)
            .where(
                Notification.status.in_(
                    [NotificationStatus.scheduled, NotificationStatus.failed]
                ),
                Notification.run_at <= utc_now(),
            )
            .order_by(Notification.priority.asc(), Notification.run_at.asc())
            .limit(limit)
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

    async def list_attempts(
        self,
        notification_id: UUID,
    ) -> list[NotificationAttemptRead]:
        result = await self.session.execute(
            select(NotificationAttempt)
            .where(NotificationAttempt.notification_id == str(notification_id))
            .order_by(NotificationAttempt.attempt_number.asc())
        )
        return [
            self._attempt_to_schema(attempt)
            for attempt in result.scalars().all()
        ]

    def _to_schema(self, notification: Notification) -> NotificationRead:
        return NotificationRead(
            id=UUID(notification.id),
            channel=notification.channel,
            recipient=notification.recipient,
            subject=notification.subject,
            body=notification.body,
            priority=notification.priority,
            attempt_count=notification.attempt_count,
            max_attempts=notification.max_attempts,
            last_error=notification.last_error,
            metadata=notification.metadata_,
            status=notification.status,
            run_at=notification.run_at,
            created_at=notification.created_at,
        )

    def _attempt_to_schema(
        self,
        attempt: NotificationAttempt,
    ) -> NotificationAttemptRead:
        return NotificationAttemptRead(
            id=UUID(attempt.id),
            notification_id=UUID(attempt.notification_id),
            attempt_number=attempt.attempt_number,
            status=attempt.status,
            error_message=attempt.error_message,
            started_at=attempt.started_at,
            finished_at=attempt.finished_at,
        )
