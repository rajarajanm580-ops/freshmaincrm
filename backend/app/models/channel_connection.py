
from datetime import datetime, timezone
from typing import Optional, Any

from sqlalchemy import UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import SQLModel, Field


def utc_now():
    return datetime.now(timezone.utc)


class ChannelConnection(SQLModel, table=True):
    __tablename__ = "channelconnection"

    __table_args__ = (
        UniqueConstraint(
            "channel",
            "account_id",
            name="uq_channel_account",
        ),
        UniqueConstraint(
            "company_id",
            "channel",
            "account_id",
            name="uq_company_channel_account",
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)

    company_id: int = Field(
        foreign_key="company.id",
        index=True,
    )

    channel: str = Field(
        index=True,
        max_length=20,
    )

    account_id: str = Field(
        index=True,
        max_length=255,
    )

    account_name: Optional[str] = Field(
        default=None,
        max_length=255,
    )

    encrypted_access_token: str

    phone_number_id: Optional[str] = Field(
        default=None,
        index=True,
    )

    business_account_id: Optional[str] = Field(
        default=None,
        index=True,
    )

    page_id: Optional[str] = Field(
        default=None,
        index=True,
    )

    metadata: dict[str, Any] = Field(
        default_factory=dict,
        sa_type=JSONB,
    )

    is_active: bool = Field(default=True, index=True)

    connected_at: datetime = Field(default_factory=utc_now)

    updated_at: datetime = Field(default_factory=utc_now)
