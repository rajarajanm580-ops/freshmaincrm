
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
from zoneinfo import ZoneInfo

from sqlalchemy import func, text
from sqlmodel import Session, select

from app.models.lead import Lead
from app.models.real_estate import (
    PropertyInventory,
    RealEstateProject,
    SiteVisitBooking,
)


SITE_VISIT_TZ = ZoneInfo("Asia/Kolkata")

OPENING_HOUR = 10
CLOSING_HOUR = 17

SLOT_INTERVAL_HOURS = 1
MAX_BOOKINGS_PER_SLOT = 3

ACTIVE_BOOKING_STATUSES = ("REQUESTED", "CONFIRMED")


class SiteVisitService:
    """Manages company-scoped site-visit availability and bookings."""

    def _get_engine(self):
        from app.database.connection import engine

        if engine is None:
            raise RuntimeError("DATABASE_URL is not configured.")

        return engine

    def _validate_company_id(self, company_id: int):
        if not isinstance(company_id, int) or company_id <= 0:
            raise ValueError("A valid company ID is required.")

    def _get_local_datetime(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError(
                "The preferred visit date/time must include a timezone."
            )

        return value.astimezone(SITE_VISIT_TZ)

    def _get_slot_start(self, value: datetime) -> datetime:
        local_value = self._get_local_datetime(value)

        return local_value.replace(
            minute=0,
            second=0,
            microsecond=0,
        )

    def _validate_visit_time(self, value: datetime) -> datetime:
        local_value = self._get_local_datetime(value)
        now = datetime.now(SITE_VISIT_TZ)

        if local_value <= now:
            raise ValueError("Please choose a future date and time.")

        if not (OPENING_HOUR <= local_value.hour < CLOSING_HOUR):
            raise ValueError(
                "Site visits are available between 10:00 AM and 5:00 PM."
            )

        return local_value

    def _get_company_property(
        self,
        session: Session,
        company_id: int,
        property_id: int,
    ):
        statement = (
            select(PropertyInventory)
            .join(
                RealEstateProject,
                PropertyInventory.project_id == RealEstateProject.id,
            )
            .where(
                PropertyInventory.id == property_id,
                PropertyInventory.company_id == company_id,
                RealEstateProject.company_id == company_id,
                PropertyInventory.availability_status == "AVAILABLE",
                RealEstateProject.status == "ACTIVE",
            )
        )

        return session.exec(statement).first()

    def _get_broker_details(
        self,
        session: Session,
        property_obj: PropertyInventory,
        company_id: int,
    ) -> dict:
        project = session.get(
            RealEstateProject,
            property_obj.project_id,
        )

        if (
            project is None
            or project.company_id != company_id
            or not project.district
        ):
            return {
                "broker_name": None,
                "broker_phone": None,
                "broker_location": None,
            }

        result = session.execute(
            text("""
                SELECT broker_name, phone_number, site_location
                FROM public.sitevisitbroker
                WHERE is_active = TRUE
                  AND LOWER(TRIM(site_location)) =
                      LOWER(TRIM(:district))
                ORDER BY id
                LIMIT 1
            """),
            {"district": project.district},
        ).mappings().first()

        if result is None:
            return {
                "broker_name": None,
                "broker_phone": None,
                "broker_location": None,
            }

        return {
            "broker_name": result["broker_name"],
            "broker_phone": result["phone_number"],
            "broker_location": result["site_location"],
        }

    def _booking_result(
        self,
        session: Session,
        booking,
        property_obj,
        company_id: int,
        duplicate: bool,
    ) -> dict:
        broker = self._get_broker_details(
            session,
            property_obj,
            company_id,
        )

        return {
            "id": booking.id,
            "company_id": booking.company_id,
            "lead_id": booking.lead_id,
            "property_id": booking.property_id,
            "preferred_visit_at": booking.preferred_visit_at,
            "booking_status": booking.booking_status,
            "duplicate": duplicate,
            "property_name": property_obj.property_name,
            "broker_name": broker["broker_name"],
            "broker_phone": broker["broker_phone"],
            "broker_location": broker["broker_location"],
            "property_address": getattr(
                property_obj,
                "property_address",
                None,
            ),
            "map_location_url": getattr(
                property_obj,
                "map_location_url",
                None,
            ),
        }

    def _count_bookings(
        self,
        session: Session,
        company_id: int,
        property_id: int,
        slot_start: datetime,
    ) -> int:
        slot_end = slot_start + timedelta(
            hours=SLOT_INTERVAL_HOURS
        )

        start_utc = slot_start.astimezone(timezone.utc)
        end_utc = slot_end.astimezone(timezone.utc)

        statement = (
            select(func.count())
            .select_from(SiteVisitBooking)
            .where(
                SiteVisitBooking.company_id == company_id,
                SiteVisitBooking.property_id == property_id,
                SiteVisitBooking.preferred_visit_at >= start_utc,
                SiteVisitBooking.preferred_visit_at < end_utc,
                SiteVisitBooking.booking_status.in_(
                    ACTIVE_BOOKING_STATUSES
                ),
            )
        )

        return session.execute(statement).scalar_one()

    def _lock_slot(
        self,
        session: Session,
        db_engine,
        company_id: int,
        property_id: int,
        slot_start: datetime,
    ):
        if db_engine.dialect.name != "postgresql":
            return

        lock_value = (
            f"{company_id}:{property_id}:{slot_start.isoformat()}"
        )

        lock_key = int.from_bytes(
            sha256(lock_value.encode("utf-8")).digest()[:8],
            byteorder="big",
            signed=True,
        )

        session.execute(
            text("SELECT pg_advisory_xact_lock(:lock_key)"),
            {"lock_key": lock_key},
        )

    def get_available_slots(
        self,
        company_id: int,
        property_id: int,
        visit_date: date,
    ) -> list[dict]:
        self._validate_company_id(company_id)

        db_engine = self._get_engine()
        now = datetime.now(SITE_VISIT_TZ)

        if visit_date < now.date():
            raise ValueError("Please choose today or a future date.")

        available_slots = []

        with Session(db_engine) as session:
            property_obj = self._get_company_property(
                session,
                company_id,
                property_id,
            )

            if property_obj is None:
                raise ValueError(
                    "The selected property could not be found "
                    "in this company's available inventory."
                )

            for hour in range(
                OPENING_HOUR,
                CLOSING_HOUR,
                SLOT_INTERVAL_HOURS,
            ):
                slot_start = datetime.combine(
                    visit_date,
                    time(hour=hour),
                    tzinfo=SITE_VISIT_TZ,
                )

                if slot_start <= now:
                    continue

                booked_count = self._count_bookings(
                    session,
                    company_id,
                    property_id,
                    slot_start,
                )

                remaining = MAX_BOOKINGS_PER_SLOT - booked_count

                if remaining > 0:
                    available_slots.append({
                        "slot": slot_start,
                        "booked_count": booked_count,
                        "remaining": remaining,
                        "capacity": MAX_BOOKINGS_PER_SLOT,
                    })

        return available_slots

    def create_booking(
        self,
        company_id: int,
        customer_id: str,
        property_id: int,
        preferred_visit_at: datetime,
    ) -> dict:
        self._validate_company_id(company_id)

        db_engine = self._get_engine()

        if not customer_id:
            raise ValueError("Customer ID is required.")

        local_visit_at = self._validate_visit_time(
            preferred_visit_at
        )

        slot_start = self._get_slot_start(local_visit_at)
        slot_end = slot_start + timedelta(
            hours=SLOT_INTERVAL_HOURS
        )

        start_utc = slot_start.astimezone(timezone.utc)
        end_utc = slot_end.astimezone(timezone.utc)
        visit_utc = local_visit_at.astimezone(timezone.utc)

        with Session(db_engine) as session:
            lead_statement = select(Lead).where(
                Lead.customer_id == customer_id,
                Lead.company_id == company_id,
            )

            lead = session.exec(lead_statement).first()

            if lead is None:
                raise ValueError(
                    "No existing lead was found for this customer "
                    "in this company. Please complete the enquiry first."
                )

            property_obj = self._get_company_property(
                session,
                company_id,
                property_id,
            )

            if property_obj is None:
                raise ValueError(
                    "The selected property could not be found "
                    "in this company's available inventory."
                )

            self._lock_slot(
                session,
                db_engine,
                company_id,
                property_id,
                slot_start,
            )

            existing_statement = select(SiteVisitBooking).where(
                SiteVisitBooking.company_id == company_id,
                SiteVisitBooking.customer_id == customer_id,
                SiteVisitBooking.property_id == property_id,
                SiteVisitBooking.preferred_visit_at >= start_utc,
                SiteVisitBooking.preferred_visit_at < end_utc,
                SiteVisitBooking.booking_status.in_(
                    ACTIVE_BOOKING_STATUSES
                ),
            )

            existing_booking = session.exec(
                existing_statement
            ).first()

            if existing_booking is not None:
                result = self._booking_result(
                    session,
                    existing_booking,
                    property_obj,
                    company_id,
                    True,
                )
                session.rollback()
                return result

            booked_count = self._count_bookings(
                session,
                company_id,
                property_id,
                slot_start,
            )

            if booked_count >= MAX_BOOKINGS_PER_SLOT:
                raise ValueError(
                    "Sorry, this time slot is fully booked. "
                    "Please choose another available slot."
                )

            booking = SiteVisitBooking(
                company_id=company_id,
                lead_id=lead.id,
                property_id=property_id,
                customer_id=customer_id,
                preferred_visit_at=visit_utc,
                booking_status="REQUESTED",
            )

            session.add(booking)

            lead.lead_status = "SITE_VISIT"
            lead.updated_at = datetime.now(timezone.utc)
            session.add(lead)

            session.commit()
            session.refresh(booking)

            return self._booking_result(
                session,
                booking,
                property_obj,
                company_id,
                False,
            )


site_visit_service = SiteVisitService()
