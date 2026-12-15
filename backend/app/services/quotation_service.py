
from datetime import datetime, timezone
from uuid import uuid4

from sqlmodel import Session, select

from app.database.connection import engine
from app.models.quotation import Quotation
from app.models.lead import Lead
from app.models.real_estate import PropertyInventory
from app.schemas.quotation import QuotationCreate


VALID_STATUSES = {
    "DRAFT",
    "SENT",
    "ACCEPTED",
    "REJECTED",
    "EXPIRED",
}


class QuotationService:

    @staticmethod
    def create_quotation(payload: QuotationCreate, company_id: int):
        if engine is None:
            raise RuntimeError("Database is not configured.")

        if not company_id or company_id <= 0:
            raise ValueError("Valid company ID is required.")

        with Session(engine) as session:
            lead = session.get(Lead, payload.lead_id)

            if lead is None or lead.company_id != company_id:
                raise ValueError("CRM lead not found.")

            property_obj = session.get(
                PropertyInventory,
                payload.property_id,
            )

            if property_obj is None or property_obj.company_id != company_id:
                raise ValueError("Property inventory not found.")

            if property_obj.project_id:
                from app.models.real_estate import RealEstateProject

                project = session.get(
                    RealEstateProject,
                    property_obj.project_id,
                )

                if project is None or project.company_id != company_id:
                    raise ValueError("Property project not found.")

            if property_obj.availability_status.upper() != "AVAILABLE":
                raise ValueError("Selected property is not available.")

            property_price = float(property_obj.price)

            if payload.discount > property_price + payload.additional_charges:
                raise ValueError(
                    "Discount cannot exceed the quotation amount."
                )

            total_amount = (
                property_price
                + payload.additional_charges
                - payload.discount
            )

            quotation = Quotation(
                company_id=company_id,
                quotation_number=(
                    f"QUO-{datetime.now().strftime('%Y%m%d')}-"
                    f"{uuid4().hex[:6].upper()}"
                ),
                lead_id=lead.id,
                customer_id=lead.customer_id,
                customer_name=lead.customer_name,
                contact_number=lead.contact_number,
                property_id=property_obj.id,
                property_name=property_obj.property_name,
                property_type=property_obj.property_type,
                property_location=property_obj.property_address,
                property_price=property_price,
                additional_charges=payload.additional_charges,
                discount=payload.discount,
                total_amount=total_amount,
                status="DRAFT",
                valid_until=payload.valid_until,
                notes=payload.notes,
            )

            session.add(quotation)
            session.commit()
            session.refresh(quotation)

            return quotation

    @staticmethod
    def get_all_quotations(company_id: int):
        if engine is None:
            raise RuntimeError("Database is not configured.")

        with Session(engine) as session:
            return session.exec(
                select(Quotation)
                .where(Quotation.company_id == company_id)
                .order_by(Quotation.created_at.desc())
            ).all()

    @staticmethod
    def get_quotation_by_id(quotation_id: int, company_id: int):
        if engine is None:
            raise RuntimeError("Database is not configured.")

        with Session(engine) as session:
            return session.exec(
                select(Quotation).where(
                    Quotation.id == quotation_id,
                    Quotation.company_id == company_id,
                )
            ).first()

    @staticmethod
    def update_status(
        quotation_id: int,
        new_status: str,
        company_id: int,
    ):
        if engine is None:
            raise RuntimeError("Database is not configured.")

        new_status = new_status.upper()

        if new_status not in VALID_STATUSES:
            raise ValueError("Invalid quotation status.")

        with Session(engine) as session:
            quotation = session.exec(
                select(Quotation).where(
                    Quotation.id == quotation_id,
                    Quotation.company_id == company_id,
                )
            ).first()

            if quotation is None:
                return None

            quotation.status = new_status
            quotation.updated_at = datetime.now(timezone.utc)

            session.add(quotation)
            session.commit()
            session.refresh(quotation)

            return quotation


quotation_service = QuotationService()
