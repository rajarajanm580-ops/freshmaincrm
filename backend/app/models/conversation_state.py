from datetime import datetime, timezone
from typing import Any

from sqlalchemy import PrimaryKeyConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import SQLModel, Field


def utc_now():
    return datetime.now(timezone.utc)


class ConversationState(SQLModel, table=True):

    __tablename__ = "conversationstate"

    __table_args__ = (
        PrimaryKeyConstraint(
            "company_id",
            "customer_id",
            name="conversationstate_pkey",
        ),
    )

    company_id: int = Field(
        foreign_key="company.id",
        index=True,
    )

    customer_id: str = Field()

    state: str

    context: dict[str, Any] = Field(
        default_factory=dict,
        sa_type=JSONB,
    )

    updated_at: datetime = Field(
        default_factory=utc_now,
    )