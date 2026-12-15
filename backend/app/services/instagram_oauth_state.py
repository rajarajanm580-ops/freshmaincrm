
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlmodel import Session, select

from app.database.connection import engine
from app.models.company import Company
from app.models.instagram_connection import InstagramOAuthState


class InstagramOAuthStateService:
    """Persist secure, single-use OAuth states for CRM companies."""

    STATE_EXPIRY_MINUTES = 10

    def create_state(self, company_id: int) -> str:
        if not isinstance(company_id, int) or company_id <= 0:
            raise ValueError("Valid company ID is required.")

        if engine is None:
            raise RuntimeError("Database is not configured.")

        raw_state = secrets.token_urlsafe(32)
        state_hash = hashlib.sha256(
            raw_state.encode("utf-8")
        ).hexdigest()

        now = datetime.now(timezone.utc)

        with Session(engine) as session:
            company = session.get(Company, company_id)

            if company is None or not company.is_active:
                raise ValueError("Company does not exist or is inactive.")

            record = InstagramOAuthState(
                company_id=company_id,
                tenant_id=str(company_id),
                state_hash=state_hash,
                expires_at=now + timedelta(
                    minutes=self.STATE_EXPIRY_MINUTES
                ),
            )

            session.add(record)
            session.commit()

        return raw_state

    def consume_state(self, raw_state: str) -> int | None:
        """Validate and consume an OAuth state exactly once."""

        if not raw_state or not raw_state.strip():
            return None

        if engine is None:
            raise RuntimeError("Database is not configured.")

        state_hash = hashlib.sha256(
            raw_state.encode("utf-8")
        ).hexdigest()

        now = datetime.now(timezone.utc)

        with Session(engine) as session:
            statement = (
                select(InstagramOAuthState)
                .where(
                    InstagramOAuthState.state_hash == state_hash,
                    InstagramOAuthState.consumed_at.is_(None),
                )
                .with_for_update()
            )

            record = session.exec(statement).first()

            if record is None:
                return None

            expires_at = record.expires_at

            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(
                    tzinfo=timezone.utc
                )

            if expires_at <= now:
                return None

            company_id = record.company_id

            if not company_id:
                return None

            company = session.get(Company, company_id)

            if company is None or not company.is_active:
                return None

            record.consumed_at = now
            session.add(record)
            session.commit()

            return company_id


instagram_oauth_state_service = InstagramOAuthStateService()
