
from datetime import datetime, timezone, date
from typing import Optional

from sqlmodel import SQLModel, Field


def utc_now():
    return datetime.now(timezone.utc)


class Quotation(SQLModel, table=True):
    __tablename__ = "quotation"

    id: Optional[int] = Field(default=None, primary_key=True)

    # Company ownership
    company_id: Optional[int] = Field(
        default=None,
        foreign_key="company.id",
        index=True,
    )

    # Unique quotation reference
    quotation_number: str = Field(
        index=True,
        unique=True,
    )

    # CRM lead relationship
    lead_id: int = Field(
        foreign_key="lead.id",
        index=True,
    )

    customer_id: str = Field(index=True)
    customer_name: Optional[str] = None
    contact_number: Optional[str] = None

    # Property relationship
    property_id: int = Field(
        foreign_key="propertyinventory.id",
        index=True,
    )

    # Saved property details for historical quotation
    property_name: str
    property_type: Optional[str] = None
    property_location: Optional[str] = None

    # Price snapshot
    property_price: float = Field(ge=0)

    # Financial details
    additional_charges: float = Field(default=0, ge=0)
    discount: float = Field(default=0, ge=0)
    total_amount: float = Field(ge=0)

    # Quotation lifecycle
    status: str = Field(
        default="DRAFT",
        index=True,
    )

    valid_until: Optional[date] = None

    notes: Optional[str] = None

    created_at: datetime = Field(
        default_factory=utc_now,
        index=True,
    )

    updated_at: datetime = Field(
        default_factory=utc_now,
    )
