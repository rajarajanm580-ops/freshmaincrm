
from datetime import datetime, timedelta, timezone

from sqlmodel import Session, select

from app.database.connection import engine
from app.models.company import Company
from app.models.instagram_connection import InstagramConnection
from app.services.instagram_token_crypto import instagram_token_crypto


class InstagramConnectionService:
    """Manage encrypted Instagram connections for CRM companies."""

    def _get_engine(self):
        if engine is None:
            raise RuntimeError("Database is not configured.")
        return engine

    def save_connection(
        self,
        company_id: int,
        instagram_account_id: str,
        access_token: str,
        instagram_username: str | None = None,
        meta_user_id: str | None = None,
        facebook_page_id: str | None = None,
        expires_in: int | None = None,
        scopes: list[str] | None = None,
    ) -> InstagramConnection:

        if not isinstance(company_id, int) or company_id <= 0:
            raise ValueError("A valid company ID is required.")

        if not instagram_account_id or not instagram_account_id.strip():
            raise ValueError("Instagram account ID is required.")

        if not access_token:
            raise ValueError("Instagram access token is required.")

        db_engine = self._get_engine()
        instagram_account_id = instagram_account_id.strip()
        encrypted_token = instagram_token_crypto.encrypt(access_token)

        now = datetime.now(timezone.utc)
        expires_at = (
            now + timedelta(seconds=expires_in)
            if expires_in and expires_in > 0
            else None
        )

        with Session(db_engine) as session:
            company = session.get(Company, company_id)

            if company is None or not company.is_active:
                raise ValueError("Company does not exist or is inactive.")

            existing_accounts = session.exec(
                select(InstagramConnection).where(
                    InstagramConnection.instagram_account_id
                    == instagram_account_id
                )
            ).all()

            for existing in existing_accounts:
                if existing.company_id != company_id:
                    raise ValueError(
                        "This Instagram account is already connected "
                        "to another CRM company."
                    )

            connection = session.exec(
                select(InstagramConnection).where(
                    InstagramConnection.company_id == company_id,
                    InstagramConnection.instagram_account_id
                    == instagram_account_id,
                )
            ).first()

            if connection is None:
                connection = InstagramConnection(
                    company_id=company_id,
                    tenant_id=str(company_id),
                    instagram_account_id=instagram_account_id,
                    encrypted_access_token=encrypted_token,
                )

            connection.tenant_id = str(company_id)
            connection.instagram_username = instagram_username
            connection.meta_user_id = meta_user_id
            connection.facebook_page_id = facebook_page_id
            connection.encrypted_access_token = encrypted_token
            connection.token_expires_at = expires_at
            connection.scopes = ",".join(scopes) if scopes else None
            connection.is_active = True
            connection.updated_at = now

            session.add(connection)
            session.commit()
            session.refresh(connection)

            return connection

    def get_connection_by_account(
        self,
        company_id: int,
        instagram_account_id: str,
    ) -> InstagramConnection | None:

        if not isinstance(company_id, int) or company_id <= 0:
            raise ValueError("A valid company ID is required.")

        if not instagram_account_id:
            return None

        with Session(self._get_engine()) as session:
            return session.exec(
                select(InstagramConnection).where(
                    InstagramConnection.company_id == company_id,
                    InstagramConnection.instagram_account_id
                    == instagram_account_id,
                    InstagramConnection.is_active.is_(True),
                )
            ).first()

    def get_connection_for_instagram_account(
        self,
        instagram_account_id: str,
    ) -> InstagramConnection | None:
        """Resolve exactly one active CRM connection for an Instagram account."""

        if not instagram_account_id:
            return None

        with Session(self._get_engine()) as session:
            connections = session.exec(
                select(InstagramConnection).where(
                    InstagramConnection.instagram_account_id
                    == str(instagram_account_id),
                    InstagramConnection.is_active.is_(True),
                )
            ).all()

            if len(connections) > 1:
                raise RuntimeError(
                    "Multiple active companies are connected to this "
                    "Instagram account. Check the database."
                )

            return connections[0] if connections else None

    def get_tenant_connections(
        self,
        company_id: int,
    ) -> list[InstagramConnection]:

        if not isinstance(company_id, int) or company_id <= 0:
            raise ValueError("A valid company ID is required.")

        with Session(self._get_engine()) as session:
            return session.exec(
                select(InstagramConnection).where(
                    InstagramConnection.company_id == company_id,
                    InstagramConnection.is_active.is_(True),
                )
            ).all()

    def get_access_token(
        self,
        company_id: int,
        instagram_account_id: str,
    ) -> str | None:

        connection = self.get_connection_by_account(
            company_id,
            instagram_account_id,
        )

        if connection is None:
            return None

        return instagram_token_crypto.decrypt(
            connection.encrypted_access_token
        )

    def disconnect_account(
        self,
        company_id: int,
        instagram_account_id: str,
    ) -> bool:

        if not isinstance(company_id, int) or company_id <= 0:
            raise ValueError("A valid company ID is required.")

        with Session(self._get_engine()) as session:
            connection = session.exec(
                select(InstagramConnection).where(
                    InstagramConnection.company_id == company_id,
                    InstagramConnection.instagram_account_id
                    == instagram_account_id,
                    InstagramConnection.is_active.is_(True),
                )
            ).first()

            if connection is None:
                return False

            connection.is_active = False
            connection.updated_at = datetime.now(timezone.utc)

            session.add(connection)
            session.commit()

            return True


instagram_connection_service = InstagramConnectionService()
