
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlmodel import Session, select
from sqlalchemy import or_

from app.core.auth_dependencies import get_current_user
from app.database.connection import engine
from app.models.user import User
from app.models.real_estate import RealEstateProject, PropertyInventory


router = APIRouter(
    dependencies=[Depends(get_current_user)]
)

SUPPORTED_DISTRICTS = (
    "Salem",
    "Namakkal",
    "Coimbatore",
    "Trichy",
)


def get_company_id(current_user: User) -> int:
    if current_user.company_id is None:
        raise HTTPException(
            status_code=403,
            detail="Your account is not associated with a company.",
        )
    return current_user.company_id


def get_db_engine():
    if engine is None:
        raise HTTPException(
            status_code=503,
            detail="Database is not configured.",
        )
    return engine


# ---------------------------------------------------------
# REQUEST SCHEMAS
# ---------------------------------------------------------

class ProjectCreate(BaseModel):
    project_name: str = Field(min_length=2, max_length=255)
    project_type: str = Field(min_length=2, max_length=100)
    district: Optional[str] = None
    location: str = Field(min_length=2, max_length=255)
    area_locality: Optional[str] = None
    description: Optional[str] = None
    starting_price: float = Field(default=0, ge=0)
    photo_urls: Optional[list[str]] = None


class PropertyCreate(BaseModel):
    project_id: int
    property_name: str = Field(min_length=2, max_length=255)
    property_type: str
    area_sqft: Optional[float] = Field(default=None, gt=0)
    bhk: Optional[int] = Field(default=None, ge=1)
    price: float = Field(ge=0)
    rate_per_sqft: Optional[float] = Field(default=None, ge=0)
    photo_urls: Optional[list[str]] = None
    availability_status: str = "AVAILABLE"
    description: Optional[str] = None
    broker_name: Optional[str] = None
    broker_phone: Optional[str] = None
    property_address: Optional[str] = None
    map_location_url: Optional[str] = None


class PropertyUpdate(BaseModel):
    property_name: Optional[str] = None
    property_type: Optional[str] = None
    area_sqft: Optional[float] = Field(default=None, gt=0)
    bhk: Optional[int] = Field(default=None, ge=1)
    price: Optional[float] = Field(default=None, ge=0)
    rate_per_sqft: Optional[float] = Field(default=None, ge=0)
    photo_urls: Optional[list[str]] = None
    availability_status: Optional[str] = None
    description: Optional[str] = None
    broker_name: Optional[str] = None
    broker_phone: Optional[str] = None
    property_address: Optional[str] = None
    map_location_url: Optional[str] = None


# ---------------------------------------------------------
# PROJECT MANAGEMENT
# ---------------------------------------------------------

@router.post("/projects", status_code=201)
def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
):
    """Create a real-estate project for the logged-in company."""

    company_id = get_company_id(current_user)

    district = (
        payload.district.strip().title()
        if payload.district
        else None
    )

    if district and district not in SUPPORTED_DISTRICTS:
        raise HTTPException(
            status_code=400,
            detail=f"Supported districts: {', '.join(SUPPORTED_DISTRICTS)}",
        )

    project = RealEstateProject(
        company_id=company_id,
        project_name=payload.project_name.strip(),
        project_type=payload.project_type.strip().upper(),
        district=district,
        location=payload.location.strip(),
        area_locality=payload.area_locality,
        description=payload.description,
        starting_price=payload.starting_price,
        photo_urls=payload.photo_urls,
        is_demo=False,
        status="ACTIVE",
    )

    with Session(get_db_engine()) as session:
        session.add(project)
        session.commit()
        session.refresh(project)

        return project



@router.get("/projects")
def get_all_projects(
    current_user: User = Depends(get_current_user),
):
    """Return active projects belonging only to the logged-in company."""

    company_id = get_company_id(current_user)

    with Session(get_db_engine()) as session:
        projects = session.exec(
            select(RealEstateProject).where(
                RealEstateProject.company_id == company_id,
                RealEstateProject.status == "ACTIVE",
            ).order_by(RealEstateProject.created_at.desc())
        ).all()

        return {
            "total": len(projects),
            "projects": projects,
        }

@router.get("/projects/type/{project_type}")
def get_projects_by_type(
    project_type: str,
    current_user: User = Depends(get_current_user),
):
    """Filter the company's projects by category."""

    company_id = get_company_id(current_user)

    with Session(get_db_engine()) as session:
        projects = session.exec(
            select(RealEstateProject).where(
                RealEstateProject.company_id == company_id,
                RealEstateProject.project_type == project_type.upper(),
                RealEstateProject.status == "ACTIVE",
            )
        ).all()

        return {
            "total": len(projects),
            "projects": projects,
        }


# ---------------------------------------------------------
# PROPERTY INVENTORY MANAGEMENT
# ---------------------------------------------------------

@router.post("/inventory", status_code=201)
def create_property(
    payload: PropertyCreate,
    current_user: User = Depends(get_current_user),
):
    """Add a property to a project owned by this company."""

    company_id = get_company_id(current_user)

    with Session(get_db_engine()) as session:

        project = session.exec(
            select(RealEstateProject).where(
                RealEstateProject.id == payload.project_id,
                RealEstateProject.company_id == company_id,
                RealEstateProject.status == "ACTIVE",
            )
        ).first()

        if project is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found in your company.",
            )

        property_obj = PropertyInventory(
            company_id=company_id,
            project_id=project.id,
            property_name=payload.property_name.strip(),
            property_type=payload.property_type.strip().upper(),
            area_sqft=payload.area_sqft,
            bhk=payload.bhk,
            price=payload.price,
            rate_per_sqft=payload.rate_per_sqft,
            photo_urls=payload.photo_urls,
            availability_status=payload.availability_status.upper(),
            description=payload.description,
            broker_name=payload.broker_name,
            broker_phone=payload.broker_phone,
            property_address=payload.property_address,
            map_location_url=payload.map_location_url,
        )

        session.add(property_obj)
        session.commit()
        session.refresh(property_obj)

        return property_obj


@router.get("/projects/{project_id}/inventory")
def get_project_inventory(
    project_id: int,
    current_user: User = Depends(get_current_user),
):
    """Return inventory belonging to a company-owned project."""

    company_id = get_company_id(current_user)

    with Session(get_db_engine()) as session:

        project = session.exec(
            select(RealEstateProject).where(
                RealEstateProject.id == project_id,
                RealEstateProject.company_id == company_id,
            )
        ).first()

        if project is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found.",
            )

        properties = session.exec(
            select(PropertyInventory).where(
                PropertyInventory.project_id == project_id,
                PropertyInventory.company_id == company_id,
                PropertyInventory.availability_status != "REMOVED",
            )
        ).all()

        return {
            "project_id": project_id,
            "total": len(properties),
            "properties": properties,
        }


@router.get("/inventory/{property_id}")
def get_property(
    property_id: int,
    current_user: User = Depends(get_current_user),
):
    """Return one property belonging to this company."""

    company_id = get_company_id(current_user)

    with Session(get_db_engine()) as session:
        property_obj = session.exec(
            select(PropertyInventory).where(
                PropertyInventory.id == property_id,
                PropertyInventory.company_id == company_id,
                PropertyInventory.availability_status != "REMOVED",
            )
        ).first()

        if property_obj is None:
            raise HTTPException(
                status_code=404,
                detail="Property not found.",
            )

        return property_obj


@router.patch("/inventory/{property_id}")
def update_property(
    property_id: int,
    payload: PropertyUpdate,
    current_user: User = Depends(get_current_user),
):
    """Update a property owned by this company."""

    company_id = get_company_id(current_user)

    with Session(get_db_engine()) as session:
        property_obj = session.exec(
            select(PropertyInventory).where(
                PropertyInventory.id == property_id,
                PropertyInventory.company_id == company_id,
            )
        ).first()

        if property_obj is None:
            raise HTTPException(
                status_code=404,
                detail="Property not found.",
            )

        updates = payload.dict(exclude_unset=True)

        if "property_type" in updates and updates["property_type"]:
            updates["property_type"] = updates["property_type"].upper()

        if "availability_status" in updates and updates["availability_status"]:
            updates["availability_status"] = updates["availability_status"].upper()

        for field, value in updates.items():
            setattr(property_obj, field, value)

        session.add(property_obj)
        session.commit()
        session.refresh(property_obj)

        return property_obj


@router.delete("/inventory/{property_id}")
def remove_property(
    property_id: int,
    current_user: User = Depends(get_current_user),
):
    """Soft-remove a property without deleting historical records."""

    company_id = get_company_id(current_user)

    with Session(get_db_engine()) as session:
        property_obj = session.exec(
            select(PropertyInventory).where(
                PropertyInventory.id == property_id,
                PropertyInventory.company_id == company_id,
            )
        ).first()

        if property_obj is None:
            raise HTTPException(
                status_code=404,
                detail="Property not found.",
            )

        property_obj.availability_status = "REMOVED"

        session.add(property_obj)
        session.commit()

        return {
            "message": "Property removed successfully.",
            "property_id": property_id,
        }


# ---------------------------------------------------------
# COMPANY-SCOPED PROPERTY SEARCH
# ---------------------------------------------------------

@router.get("/search")
def search_properties(
    property_type: Optional[str] = None,
    min_budget: Optional[float] = Query(default=None, ge=0),
    max_budget: Optional[float] = Query(default=None, ge=0),
    min_area: Optional[float] = Query(default=None, ge=0),
    max_area: Optional[float] = Query(default=None, ge=0),
    bhk: Optional[int] = Query(default=None, ge=1),
    location: Optional[str] = None,
    district: Optional[str] = None,
    districts: Optional[list[str]] = Query(default=None),
    current_user: User = Depends(get_current_user),
):
    """Search available properties inside the logged-in company."""

    company_id = get_company_id(current_user)

    if min_budget is not None and max_budget is not None:
        if min_budget > max_budget:
            raise HTTPException(
                status_code=400,
                detail="Minimum budget cannot exceed maximum budget.",
            )

    if min_area is not None and max_area is not None:
        if min_area > max_area:
            raise HTTPException(
                status_code=400,
                detail="Minimum area cannot exceed maximum area.",
            )

    selected_districts = SUPPORTED_DISTRICTS

    if districts:
        selected_districts = tuple(
            district_name.strip().title()
            for district_name in districts
            if district_name.strip().title() in SUPPORTED_DISTRICTS
        )

    if district:
        normalized_district = district.strip().title()

        if normalized_district not in SUPPORTED_DISTRICTS:
            return {"total": 0, "results": []}

        selected_districts = (normalized_district,)

    if not selected_districts:
        return {"total": 0, "results": []}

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
            RealEstateProject.district.in_(selected_districts),
        )
    )

    if property_type:
        statement = statement.where(
            PropertyInventory.property_type == property_type.upper()
        )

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

    if location:
        location_filter = f"%{location.strip()}%"
        statement = statement.where(
            or_(
                RealEstateProject.location.ilike(location_filter),
                RealEstateProject.area_locality.ilike(location_filter),
                PropertyInventory.property_address.ilike(location_filter),
            )
        )

    with Session(get_db_engine()) as session:
        results = session.exec(statement).all()

        return {
            "total": len(results),
            "results": [
                {
                    "property": property_obj,
                    "project": project,
                }
                for property_obj, project in results
            ],
        }
