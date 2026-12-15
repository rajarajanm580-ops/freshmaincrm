
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import SQLModel, Field


def utc_now():
    return datetime.now(timezone.utc)


class Lead(SQLModel, table=True):

    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "customer_id",
            name="uq_lead_company_customer",
        ),
    )

    id: Optional[int] = Field(
        default=None,
        primary_key=True,
    )

    company_id: Optional[int] = Field(
        default=None,
        foreign_key="company.id",
        index=True,
    )

    customer_id: str = Field(index=True)

    customer_name: Optional[str] = None
    interested_service: Optional[str] = None
    budget: Optional[str] = None
    preferred_location: Optional[str] = None
    contact_number: Optional[str] = None

    requirements: str = ""

    team_size: Optional[int] = None
    daily_enquiries: Optional[int] = None

    current_crm: Optional[str] = None

    required_features: list[str] = Field(
        default_factory=list,
        sa_type=JSONB,
    )

    expected_timeline: Optional[str] = None

    lead_status: str = "NEW"

    created_at: datetime = Field(
        default_factory=utc_now,
    )

    updated_at: datetime = Field(
        default_factory=utc_now,
    )
