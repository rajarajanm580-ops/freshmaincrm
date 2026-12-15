
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Any

from app.core.auth_dependencies import get_current_user
from app.models.user import User
from app.services.lead_repository import lead_repository

router = APIRouter(dependencies=[Depends(get_current_user)])


class InstagramLeadRequest(BaseModel):
    customer_id: str = Field(min_length=1, max_length=100)
    customer_name: str = Field(default="Instagram Customer", max_length=200)


def get_company_id(current_user: User) -> int:
    if current_user.company_id is None:
        raise HTTPException(
            status_code=403,
            detail="User is not associated with a company.",
        )
    return current_user.company_id


@router.get("/")
def get_all_leads(current_user: User = Depends(get_current_user)):
    company_id = get_company_id(current_user)
    leads = lead_repository.get_all_leads(company_id=company_id)
    return {"total": len(leads), "leads": leads}


@router.get("/{customer_id}")
def get_lead(
    customer_id: str,
    current_user: User = Depends(get_current_user),
):
    company_id = get_company_id(current_user)
    lead = lead_repository.get_lead(
        customer_id=customer_id,
        company_id=company_id,
    )

    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")

    return lead


@router.patch("/{customer_id}/status")
def update_lead_status(
    customer_id: str,
    status_data: dict[str, Any],
    current_user: User = Depends(get_current_user),
):
    company_id = get_company_id(current_user)
    status = status_data.get("status")

    if not status:
        raise HTTPException(status_code=400, detail="Lead status is required.")

    try:
        lead = lead_repository.update_lead_status(
            customer_id=customer_id,
            status=status,
            company_id=company_id,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")

    return lead


@router.post("/")
def create_or_update_lead(
    lead_data: dict[str, Any],
    current_user: User = Depends(get_current_user),
):
    company_id = get_company_id(current_user)

    try:
        lead = lead_repository.save_lead(
            lead_data=lead_data,
            company_id=company_id,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    return lead_repository._lead_to_dict(lead)


@router.post("/instagram")
def create_instagram_lead(
    payload: InstagramLeadRequest,
    current_user: User = Depends(get_current_user),
):
    company_id = get_company_id(current_user)

    existing = lead_repository.get_lead(
        customer_id=payload.customer_id,
        company_id=company_id,
    )

    try:
        lead = lead_repository.save_lead(
            lead_data={
                "customer_id": payload.customer_id,
                "customer_name": payload.customer_name,
                "interested_service": "Instagram",
                "lead_status": "NEW",
            },
            company_id=company_id,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    return {
        "created": existing is None,
        "message": (
            "Instagram lead created successfully."
            if existing is None
            else "Existing CRM lead updated."
        ),
        "lead": lead_repository._lead_to_dict(lead),
    }
