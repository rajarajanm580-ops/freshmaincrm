
from datetime import datetime, date
from typing import Optional

from pydantic import BaseModel, Field


class QuotationCreate(BaseModel):
    lead_id: int
    property_id: int

    additional_charges: float = Field(default=0, ge=0)
    discount: float = Field(default=0, ge=0)

    valid_until: Optional[date] = None
    notes: Optional[str] = None


class QuotationStatusUpdate(BaseModel):
    status: str


class QuotationResponse(BaseModel):
    id: int
    quotation_number: str

    lead_id: int
    customer_id: str
    customer_name: Optional[str] = None
    contact_number: Optional[str] = None

    property_id: int
    property_name: str
    property_type: Optional[str] = None
    property_location: Optional[str] = None

    property_price: float
    additional_charges: float
    discount: float
    total_amount: float

    status: str
    valid_until: Optional[date] = None
    notes: Optional[str] = None

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
