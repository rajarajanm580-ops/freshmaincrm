
from typing import Optional

from sqlalchemy import or_
from sqlmodel import Session, select

from app.database.connection import engine
from app.models.real_estate import (
    RealEstateProject,
    PropertyInventory,
)
from app.models.company_district import CompanyDistrict


class RealEstateRepository:

    def get_session(self):
        if engine is None:
            raise RuntimeError("DATABASE_URL is not configured.")

        return Session(engine)

    def get_company_districts(self, company_id: int) -> list[str]:
        """Return active districts configured for a company."""
        with self.get_session() as session:
            statement = (
                select(CompanyDistrict.district)
                .where(
                    CompanyDistrict.company_id == company_id,
                    CompanyDistrict.is_active == True,
                )
                .order_by(CompanyDistrict.district)
            )

            return session.exec(statement).all()

    def _get_active_districts(self, session, company_id: int) -> list[str]:
        statement = select(CompanyDistrict.district).where(
            CompanyDistrict.company_id == company_id,
            CompanyDistrict.is_active == True,
        )

        return [
            district.strip().title()
            for district in session.exec(statement).all()
            if isinstance(district, str) and district.strip()
        ]

    def _validate_districts(
        self,
        requested_districts,
        allowed_districts: list[str],
    ) -> Optional[list[str]]:
        """Return validated district names, or None for invalid input."""
        if not isinstance(requested_districts, (list, tuple, set)):
            return None

        normalized = []

        for item in requested_districts:
            if not isinstance(item, str):
                return None

            district = item.strip().title()

            if district not in allowed_districts:
                return None

            if district not in normalized:
                normalized.append(district)

        return normalized

    def get_all_projects(self, company_id: int):
        with self.get_session() as session:
            districts = self._get_active_districts(session, company_id)

            if not districts:
                return []

            statement = select(RealEstateProject).where(
                RealEstateProject.company_id == company_id,
                RealEstateProject.status == "ACTIVE",
                RealEstateProject.district.in_(districts),
            )

            return session.exec(statement).all()

    def get_project_by_type(
        self,
        company_id: int,
        project_type: str,
    ):
        with self.get_session() as session:
            districts = self._get_active_districts(session, company_id)

            if not districts:
                return []

            statement = select(RealEstateProject).where(
                RealEstateProject.company_id == company_id,
                RealEstateProject.project_type == project_type,
                RealEstateProject.status == "ACTIVE",
                RealEstateProject.district.in_(districts),
            )

            return session.exec(statement).all()

    def get_properties_by_project(
        self,
        company_id: int,
        project_id: int,
    ):
        with self.get_session() as session:
            districts = self._get_active_districts(session, company_id)

            if not districts:
                return []

            statement = (
                select(PropertyInventory)
                .join(
                    RealEstateProject,
                    PropertyInventory.project_id == RealEstateProject.id,
                )
                .where(
                    PropertyInventory.company_id == company_id,
                    RealEstateProject.company_id == company_id,
                    PropertyInventory.project_id == project_id,
                    PropertyInventory.availability_status == "AVAILABLE",
                    RealEstateProject.status == "ACTIVE",
                    RealEstateProject.district.in_(districts),
                )
            )

            return session.exec(statement).all()

    def get_property_by_id(
        self,
        company_id: int,
        property_id: int,
    ):
        with self.get_session() as session:
            districts = self._get_active_districts(session, company_id)

            if not districts:
                return None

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
                    RealEstateProject.district.in_(districts),
                )
            )

            return session.exec(statement).first()

    def search_properties(
        self,
        company_id: int,
        property_type: Optional[str] = None,
        min_budget: Optional[float] = None,
        max_budget: Optional[float] = None,
        min_area: Optional[float] = None,
        max_area: Optional[float] = None,
        bhk: Optional[int] = None,
        location: Optional[str] = None,
        district: Optional[str] = None,
        districts: Optional[list[str]] = None,
    ):
        with self.get_session() as session:
            allowed_districts = self._get_active_districts(
                session,
                company_id,
            )

            if not allowed_districts:
                return []

            statement = (
                select(PropertyInventory, RealEstateProject)
                .join(
                    RealEstateProject,
                    PropertyInventory.project_id == RealEstateProject.id,
                )
                .where(
                    PropertyInventory.company_id == company_id,
                    RealEstateProject.company_id == company_id,
                    PropertyInventory.availability_status == "AVAILABLE",
                    RealEstateProject.status == "ACTIVE",
                    RealEstateProject.district.in_(allowed_districts),
                )
            )

            if property_type:
                statement = statement.where(
                    PropertyInventory.property_type == property_type
                )

            # Budget is compared against total property price.
            if min_budget is not None:
                statement = statement.where(
                    PropertyInventory.price >= min_budget
                )

            if max_budget is not None:
                statement = statement.where(
                    PropertyInventory.price <= max_budget
                )

            if min_area is not None:
                statement = statement.where(
                    PropertyInventory.area_sqft >= min_area
                )

            if max_area is not None:
                statement = statement.where(
                    PropertyInventory.area_sqft <= max_area
                )

            if bhk is not None:
                statement = statement.where(
                    PropertyInventory.bhk == bhk
                )

            # Validate multiple selected districts against this company.
            if districts is not None:
                normalized_districts = self._validate_districts(
                    districts,
                    allowed_districts,
                )

                if not normalized_districts:
                    return []

                statement = statement.where(
                    RealEstateProject.district.in_(normalized_districts)
                )

            elif district:
                normalized_district = district.strip().title()

                if normalized_district not in allowed_districts:
                    return []

                statement = statement.where(
                    RealEstateProject.district == normalized_district
                )

            # Location can be one of this company's districts or a locality.
            if location:
                normalized_location = location.strip()
                normalized_district = normalized_location.title()

                if normalized_district in allowed_districts:
                    statement = statement.where(
                        RealEstateProject.district == normalized_district
                    )
                else:
                    statement = statement.where(
                        or_(
                            RealEstateProject.location.ilike(
                                f"%{normalized_location}%"
                            ),
                            RealEstateProject.area_locality.ilike(
                                f"%{normalized_location}%"
                            ),
                        )
                    )

            return session.exec(statement).all()


real_estate_repository = RealEstateRepository()
