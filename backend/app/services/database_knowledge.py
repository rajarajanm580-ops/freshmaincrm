
from sqlalchemy import text
from sqlmodel import Session, select

from app.database.connection import engine
from app.models.automation import Automation


class DatabaseKnowledge:

    def _get_session(self):
        if engine is None:
            raise RuntimeError("DATABASE_URL is not configured.")

        return Session(engine)

    def _validate_company_id(self, company_id: int):
        if not isinstance(company_id, int) or company_id <= 0:
            raise ValueError("A valid company_id is required.")

    # --------------------------------------------------
    # COMPANY DISTRICTS
    # --------------------------------------------------

    def get_company_districts(self, company_id: int) -> list[str]:

        self._validate_company_id(company_id)

        query = text("""
            SELECT district
            FROM public.companydistrict
            WHERE company_id = :company_id
              AND is_active = TRUE
            ORDER BY district
        """)

        with self._get_session() as session:
            result = session.execute(
                query,
                {"company_id": company_id}
            )

            return [
                row["district"]
                for row in result.mappings().all()
            ]

    # --------------------------------------------------
    # COMPANY AUTOMATIONS
    # --------------------------------------------------

    def get_active_automations(
        self,
        company_id: int
    ) -> list[dict]:

        self._validate_company_id(company_id)

        with self._get_session() as session:
            statement = (
                select(Automation)
                .where(
                    Automation.company_id == company_id,
                    Automation.is_active.is_(True)
                )
                .order_by(Automation.id)
            )

            automations = session.exec(statement).all()

            return [
                {
                    "id": item.id,
                    "company_id": item.company_id,
                    "name": item.name,
                    "keyword": item.keyword,
                    "reply_message": item.reply_message
                }
                for item in automations
            ]

    def search_relevant_automations(
        self,
        company_id: int,
        customer_message: str
    ) -> list[dict]:

        self._validate_company_id(company_id)

        if not customer_message or not customer_message.strip():
            return []

        automations = self.get_active_automations(company_id)
        message = customer_message.casefold()

        return [
            automation
            for automation in automations
            if automation["keyword"]
            and automation["keyword"].strip().casefold() in message
        ]

    # --------------------------------------------------
    # APPROVED BUSINESS SERVICES
    # --------------------------------------------------

    def get_approved_services(
        self,
        company_id: int
    ) -> list[dict]:

        self._validate_company_id(company_id)

        query = text("""
            SELECT
                id,
                company_id,
                division_id,
                code,
                name,
                short_description,
                full_description,
                customer_requirements,
                deliverables,
                process_steps
            FROM public.businessservice
            WHERE company_id = :company_id
              AND is_active = TRUE
              AND approval_status = 'APPROVED'
            ORDER BY id
        """)

        with self._get_session() as session:
            result = session.execute(
                query,
                {"company_id": company_id}
            )

            return [
                dict(row)
                for row in result.mappings().all()
            ]

    # --------------------------------------------------
    # SERVICE QUESTIONS FOR ONE COMPANY
    # --------------------------------------------------

    def get_service_questions(
        self,
        company_id: int
    ) -> list[dict]:

        self._validate_company_id(company_id)

        query = text("""
            SELECT
                q.id,
                s.company_id,
                q.service_id,
                s.code AS service_code,
                s.name AS service_name,
                q.question_key,
                q.question_text,
                q.answer_type,
                q.options,
                q.answer_field,
                q.allow_other,
                q.allow_skip,
                q.display_order,
                q.is_required
            FROM public.servicequestion q
            INNER JOIN public.businessservice s
                ON s.id = q.service_id
            WHERE s.company_id = :company_id
              AND q.is_active = TRUE
              AND s.is_active = TRUE
              AND s.approval_status = 'APPROVED'
            ORDER BY
                q.service_id,
                q.display_order,
                q.id
        """)

        with self._get_session() as session:
            result = session.execute(
                query,
                {"company_id": company_id}
            )

            return [
                dict(row)
                for row in result.mappings().all()
            ]

    # --------------------------------------------------
    # QUESTIONS FOR ONE COMPANY'S SELECTED SERVICE
    # --------------------------------------------------

    def get_questions_for_service(
        self,
        company_id: int,
        service_id: int
    ) -> list[dict]:

        self._validate_company_id(company_id)

        query = text("""
            SELECT
                q.id,
                s.company_id,
                q.service_id,
                s.code AS service_code,
                s.name AS service_name,
                q.question_key,
                q.question_text,
                q.answer_type,
                q.options,
                q.answer_field,
                q.allow_other,
                q.allow_skip,
                q.display_order,
                q.is_required
            FROM public.servicequestion q
            INNER JOIN public.businessservice s
                ON s.id = q.service_id
            WHERE q.service_id = :service_id
              AND s.company_id = :company_id
              AND q.is_active = TRUE
              AND s.is_active = TRUE
              AND s.approval_status = 'APPROVED'
            ORDER BY
                q.display_order,
                q.id
        """)

        with self._get_session() as session:
            result = session.execute(
                query,
                {
                    "company_id": company_id,
                    "service_id": service_id
                }
            )

            return [
                dict(row)
                for row in result.mappings().all()
            ]

    # --------------------------------------------------
    # APPROVED COMPANY FAQs
    # --------------------------------------------------

    def get_approved_faqs(
        self,
        company_id: int
    ) -> list[dict]:

        self._validate_company_id(company_id)

        query = text("""
            SELECT
                id,
                company_id,
                service_id,
                question,
                answer
            FROM public.businessfaq
            WHERE company_id = :company_id
              AND approval_status = 'APPROVED'
              AND is_active = TRUE
            ORDER BY id
        """)

        with self._get_session() as session:
            result = session.execute(
                query,
                {"company_id": company_id}
            )

            return [
                dict(row)
                for row in result.mappings().all()
            ]

    # --------------------------------------------------
    # APPROVED PACKAGES FOR ONE COMPANY
    # --------------------------------------------------

    def get_approved_packages(
        self,
        company_id: int
    ) -> list[dict]:

        self._validate_company_id(company_id)

        query = text("""
            SELECT
                p.id,
                s.company_id,
                p.service_id,
                s.name AS service_name,
                p.name,
                p.description,
                p.features,
                CAST(p.price_amount AS FLOAT) AS price_amount,
                p.currency,
                p.price_type,
                p.delivery_timeline
            FROM public.servicepackage p
            INNER JOIN public.businessservice s
                ON s.id = p.service_id
            WHERE s.company_id = :company_id
              AND p.is_active = TRUE
              AND p.pricing_status = 'APPROVED'
              AND s.is_active = TRUE
              AND s.approval_status = 'APPROVED'
            ORDER BY p.service_id, p.id
        """)

        with self._get_session() as session:
            result = session.execute(
                query,
                {"company_id": company_id}
            )

            return [
                dict(row)
                for row in result.mappings().all()
            ]

    # --------------------------------------------------
    # COMPLETE COMPANY-SPECIFIC BUSINESS KNOWLEDGE
    # --------------------------------------------------

    def get_knowledge(self, company_id: int) -> dict:

        self._validate_company_id(company_id)

        return {
            "company_id": company_id,
            "active_districts": self.get_company_districts(company_id),
            "active_automations": self.get_active_automations(company_id),
            "approved_services": self.get_approved_services(company_id),
            "approved_faqs": self.get_approved_faqs(company_id),
            "approved_packages": self.get_approved_packages(company_id),
            "service_questions": self.get_service_questions(company_id)
        }


database_knowledge = DatabaseKnowledge()
