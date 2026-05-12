from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class NotificationChannel(StrEnum):
    email = "email"
    sms = "sms"
    webhook = "webhook"
    in_app = "in_app"


class NotificationStatus(StrEnum):
    accepted = "accepted"
    queued = "queued"
    sent = "sent"
    failed = "failed"
    cancelled = "cancelled"


class NotificationCreate(BaseModel):
    channel: NotificationChannel
    recipient: str = Field(min_length=1, max_length=255)
    subject: str | None = Field(default=None, max_length=255)
    body: str = Field(min_length=1, max_length=5000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class NotificationRead(BaseModel):
    id: UUID
    channel: NotificationChannel
    recipient: str
    subject: str | None
    body: str
    metadata: dict[str, Any]
    status: NotificationStatus
    created_at: datetime


def utc_now() -> datetime:
    return datetime.now(UTC)
