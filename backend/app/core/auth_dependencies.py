
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session, select

from app.core.auth_security import decode_access_token
from app.database.connection import engine
from app.models.user import User
from app.models.company import Company

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> User:

    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing authentication token.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    payload = decode_access_token(credentials.credentials)

    if not payload:
        raise unauthorized

    subject = payload.get("sub")

    if not subject or not str(subject).isdigit():
        raise unauthorized

    if engine is None:
        raise HTTPException(
            status_code=503,
            detail="Database is not configured.",
        )

    with Session(engine) as session:

        user = session.exec(
            select(User).where(User.id == int(subject))
        ).first()

        if user is None or not user.is_active:
            raise unauthorized

        if user.company_id is None:
            raise HTTPException(
                status_code=403,
                detail="Your account is not associated with a company.",
            )

        company = session.exec(
            select(Company).where(
                Company.id == user.company_id,
                Company.is_active == True,
            )
        ).first()

        if company is None:
            raise HTTPException(
                status_code=403,
                detail="Your company is inactive or unavailable.",
            )

        return user
