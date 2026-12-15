from datetime import datetime, timezone
from typing import Optional

from sqlmodel import SQLModel, Field


def utc_now():
    return datetime.now(timezone.utc)


class ConversationMessage(SQLModel, table=True):
    __tablename__ = "conversationmessage"

    id: Optional[int] = Field(default=None, primary_key=True)

    company_id: int = Field(
        foreign_key="company.id",
        index=True,
    )

    customer_id: str = Field(index=True)

    tenant_id: Optional[str] = Field(
        default=None,
        index=True,
    )

    instagram_account_id: Optional[str] = Field(
        default=None,
        index=True,
    )

    customer_name: Optional[str] = Field(
        default=None,
        max_length=255,
    )

    customer_username: Optional[str] = Field(
        default=None,
        max_length=255,
        index=True,
    )

    role: str
    content: str

    created_at: datetime = Field(
        default_factory=utc_now,
        index=True,
    )