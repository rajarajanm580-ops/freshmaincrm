
from fastapi import APIRouter, Depends, HTTPException

from app.core.auth_dependencies import get_current_user
from app.models.user import User
from app.schemas.quotation import (
    QuotationCreate,
    QuotationResponse,
    QuotationStatusUpdate,
)
from app.services.quotation_service import quotation_service


router = APIRouter()


def get_company_id(current_user: User) -> int:
    if not current_user.company_id:
        raise HTTPException(
            status_code=403,
            detail="Your account is not assigned to a company.",
        )

    return current_user.company_id


@router.post("/", response_model=QuotationResponse)
def create_quotation(
    payload: QuotationCreate,
    current_user: User = Depends(get_current_user),
):
    company_id = get_company_id(current_user)

    try:
        return quotation_service.create_quotation(
            payload,
            company_id,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        )


@router.get("/")
def get_all_quotations(
    current_user: User = Depends(get_current_user),
):
    company_id = get_company_id(current_user)

    try:
        quotations = quotation_service.get_all_quotations(
            company_id
        )

        return {
            "total": len(quotations),
            "quotations": quotations,
        }

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        )


@router.get("/{quotation_id}", response_model=QuotationResponse)
def get_quotation(
    quotation_id: int,
    current_user: User = Depends(get_current_user),
):
    company_id = get_company_id(current_user)

    try:
        quotation = quotation_service.get_quotation_by_id(
            quotation_id,
            company_id,
        )

        if quotation is None:
            raise HTTPException(
                status_code=404,
                detail="Quotation not found.",
            )

        return quotation

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        )


@router.patch("/{quotation_id}/status", response_model=QuotationResponse)
def update_quotation_status(
    quotation_id: int,
    payload: QuotationStatusUpdate,
    current_user: User = Depends(get_current_user),
):
    company_id = get_company_id(current_user)

    try:
        quotation = quotation_service.update_status(
            quotation_id,
            payload.status,
            company_id,
        )

        if quotation is None:
            raise HTTPException(
                status_code=404,
                detail="Quotation not found.",
            )

        return quotation

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error),
        )
