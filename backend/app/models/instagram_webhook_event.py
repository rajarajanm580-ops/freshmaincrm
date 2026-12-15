from datetime import datetime, timezone

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


def utc_now():
    return datetime.now(timezone.utc)


class InstagramWebhookEvent(SQLModel, table=True):
    __tablename__ = "instagramwebhookevent"

    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "event_type",
            "event_id",
            name="uq_instagram_webhook_company_event",
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    company_id: int = Field(foreign_key="company.id", index=True)
    event_type: str = Field(index=True)
    event_id: str = Field(index=True)
    status: str = Field(default="processing", index=True)
    claimed_at: datetime = Field(default_factory=utc_now, index=True)
    attempt_count: int = Field(default=1)
    last_error: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=utc_now)
    processed_at: datetime | None = Field(default=None)
