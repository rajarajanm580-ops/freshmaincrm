
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.core.auth_dependencies import get_current_user
from app.database.connection import engine
from app.models.automation import Automation
from app.models.user import User
from app.schemas.automation import (
    AutomationCreate,
    AutomationResponse,
)

router = APIRouter()


def get_company_id(current_user: User) -> int:
    if not current_user.company_id:
        raise HTTPException(
            status_code=403,
            detail="Your account is not assigned to a company.",
        )
    return current_user.company_id


@router.post("/", response_model=AutomationResponse)
def create_automation(
    data: AutomationCreate,
    current_user: User = Depends(get_current_user),
):
    if engine is None:
        raise HTTPException(
            status_code=503,
            detail="Database is not configured yet",
        )

    company_id = get_company_id(current_user)

    automation = Automation(
        company_id=company_id,
        name=data.name,
        keyword=data.keyword,
        reply_message=data.reply_message,
    )

    with Session(engine) as session:
        session.add(automation)
        session.commit()
        session.refresh(automation)
        return automation


@router.get("/", response_model=list[AutomationResponse])
def list_automations(
    current_user: User = Depends(get_current_user),
):
    if engine is None:
        raise HTTPException(
            status_code=503,
            detail="Database is not configured yet",
        )

    company_id = get_company_id(current_user)

    with Session(engine) as session:
        statement = select(Automation).where(
            Automation.company_id == company_id
        )

        return session.exec(statement).all()
