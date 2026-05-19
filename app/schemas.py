from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class NotificationChannel(StrEnum):
    email = "email"
    sms = "sms"
    webhook = "webhook"
    in_app = "in_app"


class NotificationStatus(StrEnum):
    accepted = "accepted"
    scheduled = "scheduled"
    queued = "queued"
    processing = "processing"
    sent = "sent"
    failed = "failed"
    dead = "dead"
    cancelled = "cancelled"


class NotificationCreate(BaseModel):
    channel: NotificationChannel
    recipient: str = Field(min_length=1, max_length=255)
    subject: str | None = Field(default=None, max_length=255)
    body: str = Field(min_length=1, max_length=5000)
    priority: int = Field(default=5, ge=1, le=9)
    max_attempts: int = Field(default=3, ge=1, le=10)
    delay_seconds: int | None = Field(default=None, ge=0)
    run_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_schedule(self) -> "NotificationCreate":
        if self.delay_seconds is not None and self.run_at is not None:
            raise ValueError("Use either delay_seconds or run_at, not both")
        if self.run_at is not None and self.run_at.tzinfo is None:
            self.run_at = self.run_at.replace(tzinfo=UTC)
        return self

    def scheduled_time(self) -> datetime:
        if self.delay_seconds is not None:
            return utc_now() + timedelta(seconds=self.delay_seconds)
        if self.run_at is not None:
            return self.run_at.astimezone(UTC)
        return utc_now()


class NotificationRead(BaseModel):
    id: UUID
    channel: NotificationChannel
    recipient: str
    subject: str | None
    body: str
    priority: int
    attempt_count: int
    max_attempts: int
    last_error: str | None
    metadata: dict[str, Any]
    status: NotificationStatus
    run_at: datetime
    created_at: datetime


class NotificationAttemptRead(BaseModel):
    id: UUID
    notification_id: UUID
    attempt_number: int
    status: str
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None


def utc_now() -> datetime:
    return datetime.now(UTC)
