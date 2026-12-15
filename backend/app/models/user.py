
from datetime import datetime, timezone
from typing import Optional

from sqlmodel import SQLModel, Field


def utc_now():
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    username: str = Field(index=True, unique=True)
    email: str = Field(index=True, unique=True)
    hashed_password: str

    # A user belongs to one company.
    # Nullable temporarily to support existing users during migration.
    company_id: Optional[int] = Field(
        default=None,
        foreign_key="company.id",
        index=True,
    )

    role: str = "STAFF"
    is_active: bool = True
    created_at: datetime = Field(default_factory=utc_now)
