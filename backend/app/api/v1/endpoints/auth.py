
import re
from uuid import uuid4
from typing import Optional

from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.database.connection import engine
from app.models.user import User
from app.models.company import Company
from app.core.auth_dependencies import get_current_user
from app.core.auth_security import (
    hash_password,
    verify_password,
    create_access_token,
)

router = APIRouter()


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=12, max_length=128)
    company_name: Optional[str] = Field(default=None, max_length=255)


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(payload: RegisterRequest):

    if engine is None:
        raise HTTPException(
            status_code=503,
            detail="Database is not configured.",
        )

    username = payload.username.strip().lower()
    email = payload.email.strip().lower()

    if not username or not email or "@" not in email:
        raise HTTPException(
            status_code=400,
            detail="Invalid username or email.",
        )

    company_name = (
        payload.company_name.strip()
        if payload.company_name and payload.company_name.strip()
        else f"{username}'s Workspace"
    )

    slug_base = re.sub(r"[^a-z0-9]+", "-", username).strip("-")
    company_slug = f"{slug_base or 'company'}-{uuid4().hex[:8]}"

    with Session(engine) as session:

        statement = select(User).where(
            or_(
                User.username == username,
                User.email == email,
            )
        )

        existing_user = session.exec(statement).first()

        if existing_user:
            raise HTTPException(
                status_code=409,
                detail="Username or email already registered.",
            )

        company = Company(
            name=company_name,
            slug=company_slug,
            is_active=True,
        )

        try:
            session.add(company)
            session.flush()

            user = User(
                username=username,
                email=email,
                hashed_password=hash_password(payload.password),
                company_id=company.id,
                role="OWNER",
            )

            session.add(user)
            session.commit()

            session.refresh(company)
            session.refresh(user)

        except IntegrityError:
            session.rollback()
            raise HTTPException(
                status_code=409,
                detail="Username or email already registered.",
            )

        return {
            "message": "Company and owner account registered successfully",
            "company": {
                "id": company.id,
                "name": company.name,
                "slug": company.slug,
            },
            "user": {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "role": user.role,
                "company_id": user.company_id,
            },
        }


@router.post("/login")
def login_user(payload: LoginRequest):

    if engine is None:
        raise HTTPException(
            status_code=503,
            detail="Database is not configured.",
        )

    username = payload.username.strip().lower()

    with Session(engine) as session:

        statement = select(User).where(
            User.username == username
        )

        user = session.exec(statement).first()

        if (
            user is None
            or not user.is_active
            or not verify_password(
                payload.password,
                user.hashed_password,
            )
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid username or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        access_token = create_access_token(
            subject=str(user.id)
        )

        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "role": user.role,
                "company_id": user.company_id,
            },
        }


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):

    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "role": current_user.role,
        "company_id": current_user.company_id,
    }
