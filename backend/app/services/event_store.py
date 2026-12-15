from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlmodel import Session

from app.database.connection import engine
from app.models.instagram_webhook_event import InstagramWebhookEvent


class EventStore:
    # A crashed worker can be reclaimed after this lease expires.
    CLAIM_LEASE_MINUTES = 15

    @staticmethod
    def _validate(company_id: int, event_type: str, event_id: str):
        if not isinstance(company_id, int) or company_id <= 0:
            raise ValueError("A valid company_id is required.")
        if not event_type or not str(event_type).strip():
            raise ValueError("event_type is required.")
        if not event_id or not str(event_id).strip():
            raise ValueError("event_id is required.")

    @staticmethod
    def _get_engine():
        if engine is None:
            raise RuntimeError("Database is not configured.")
        return engine

    def claim(self, company_id: int, event_type: str, event_id: str) -> bool:
        """Return True only for the request that atomically owns this event."""
        self._validate(company_id, event_type, event_id)
        now = datetime.now(timezone.utc)
        stale_before = now - timedelta(minutes=self.CLAIM_LEASE_MINUTES)
        table = InstagramWebhookEvent.__table__

        statement = pg_insert(InstagramWebhookEvent).values(
            company_id=company_id,
            event_type=str(event_type).strip(),
            event_id=str(event_id).strip(),
            status="processing",
            claimed_at=now,
            attempt_count=1,
            last_error=None,
            created_at=now,
            processed_at=None,
        )
        statement = statement.on_conflict_do_update(
            constraint="uq_instagram_webhook_company_event",
            set_={
                "status": "processing",
                "claimed_at": now,
                "attempt_count": table.c.attempt_count + 1,
                "last_error": None,
                "processed_at": None,
            },
            where=or_(
                table.c.status == "failed",
                and_(
                    table.c.status == "processing",
                    table.c.claimed_at < stale_before,
                ),
            ),
        ).returning(table.c.id)

        with Session(self._get_engine()) as session:
            claimed_id = session.exec(statement).first()
            session.commit()
            return claimed_id is not None

    def complete(self, company_id: int, event_type: str, event_id: str) -> bool:
        self._validate(company_id, event_type, event_id)
        statement = (
            update(InstagramWebhookEvent)
            .where(
                InstagramWebhookEvent.company_id == company_id,
                InstagramWebhookEvent.event_type == str(event_type).strip(),
                InstagramWebhookEvent.event_id == str(event_id).strip(),
                InstagramWebhookEvent.status == "processing",
            )
            .values(
                status="completed",
                processed_at=datetime.now(timezone.utc),
                last_error=None,
            )
        )
        with Session(self._get_engine()) as session:
            result = session.exec(statement)
            session.commit()
            return result.rowcount == 1

    def fail(
        self, company_id: int, event_type: str, event_id: str, error: str
    ) -> bool:
        self._validate(company_id, event_type, event_id)
        statement = (
            update(InstagramWebhookEvent)
            .where(
                InstagramWebhookEvent.company_id == company_id,
                InstagramWebhookEvent.event_type == str(event_type).strip(),
                InstagramWebhookEvent.event_id == str(event_id).strip(),
                InstagramWebhookEvent.status == "processing",
            )
            .values(
                status="failed",
                last_error=str(error)[:4000],
                processed_at=None,
            )
        )
        with Session(self._get_engine()) as session:
            result = session.exec(statement)
            session.commit()
            return result.rowcount == 1


    # Backwards-compatible query helpers for any other existing call sites.
    def is_processed(self, company_id: int, event_type: str, event_id: str) -> bool:
        self._validate(company_id, event_type, event_id)
        from sqlmodel import select
        statement = select(InstagramWebhookEvent.id).where(
            InstagramWebhookEvent.company_id == company_id,
            InstagramWebhookEvent.event_type == str(event_type).strip(),
            InstagramWebhookEvent.event_id == str(event_id).strip(),
            InstagramWebhookEvent.status == "completed",
        )
        with Session(self._get_engine()) as session:
            return session.exec(statement).first() is not None

    def mark_processed(self, company_id: int, event_type: str, event_id: str) -> bool:
        # Legacy method now completes an already claimed event.
        return self.complete(company_id, event_type, event_id)


event_store = EventStore()
