
from sqlmodel import Session, select

from app.database.connection import engine
from app.models.company import Company
from app.services.database_knowledge import database_knowledge


class BusinessKnowledge:

    def _get_session(self):
        if engine is None:
            raise RuntimeError("DATABASE_URL is not configured.")

        return Session(engine)

    def _validate_company_id(self, company_id: int):
        if not isinstance(company_id, int) or company_id <= 0:
            raise ValueError("A valid company_id is required.")

    # --------------------------------------------------
    # COMPANY INFORMATION
    # --------------------------------------------------

    def get_business_info(self, company_id: int) -> dict:

        self._validate_company_id(company_id)

        with self._get_session() as session:
            company = session.exec(
                select(Company).where(Company.id == company_id)
            ).first()

            if company is None:
                raise ValueError(
                    f"Company {company_id} does not exist."
                )

            return {
                "company_id": company.id,
                "business_name": company.name,
                "business_type": "Real Estate",
                "location": "Tamil Nadu, India",
            }

    # --------------------------------------------------
    # COMPANY SERVICES
    # --------------------------------------------------

    def get_real_estate_services(
        self,
        company_id: int
    ) -> list[str]:

        services = database_knowledge.get_approved_services(
            company_id
        )

        return [
            service["name"]
            for service in services
            if service.get("name")
        ]

    # --------------------------------------------------
    # COMPANY DISTRICTS
    # --------------------------------------------------

    def get_districts(self, company_id: int) -> list[str]:

        return database_knowledge.get_company_districts(
            company_id
        )

    # --------------------------------------------------
    # PROJECTS
    # --------------------------------------------------

    def get_projects(self, company_id: int) -> list[dict]:

        self._validate_company_id(company_id)

        # Actual project/property information must be retrieved
        # through the company-scoped RealEstateRepository.
        # Do not return another company's project information here.
        return []

    # --------------------------------------------------
    # COMPLETE BUSINESS KNOWLEDGE
    # --------------------------------------------------

    def get_knowledge(self, company_id: int) -> dict:

        self._validate_company_id(company_id)

        return {
            "business": self.get_business_info(company_id),
            "real_estate_services": self.get_real_estate_services(
                company_id
            ),
            "supported_districts": self.get_districts(company_id),
            "projects": self.get_projects(company_id),
        }


business_knowledge = BusinessKnowledge()
