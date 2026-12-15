
from typing import Optional

from sqlalchemy import UniqueConstraint
from sqlmodel import SQLModel, Field


class CompanyDistrict(SQLModel, table=True):
    __tablename__ = "companydistrict"

    __table_args__ = (
        UniqueConstraint(
            "company_id",
            "district",
            name="uq_companydistrict_company_district",
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)

    company_id: int = Field(
        foreign_key="company.id",
        index=True,
        nullable=False,
    )

    district: str = Field(
        max_length=100,
        nullable=False,
        index=True,
    )

    is_active: bool = Field(default=True)
