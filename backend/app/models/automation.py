
from datetime import datetime, timezone
from typing import Optional

from sqlmodel import SQLModel, Field


def utc_now():
    return datetime.now(timezone.utc)


class Automation(SQLModel, table=True):

    __tablename__ = "automation"

    id: Optional[int] = Field(
        default=None,
        primary_key=True
    )

    company_id: int = Field(
        foreign_key="company.id",
        index=True
    )

    name: str
    keyword: str
    reply_message: str

    is_active: bool = True

    created_at: datetime = Field(
        default_factory=utc_now
    )
