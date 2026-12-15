
from fastapi import APIRouter

from app.api.v1.endpoints import (
    health,
    instagram,
    crm_instagram,
    crm_messages,
    webhooks,
    automation,
    leads,
    auth,
    properties,
    quotations,
)


api_router = APIRouter()

# Health
api_router.include_router(
    health.router,
    prefix="/health",
    tags=["Health"],
)

# Instagram
api_router.include_router(
    instagram.router,
    prefix="/instagram",
    tags=["Instagram"],
)

# CRM Instagram OAuth
api_router.include_router(
    crm_instagram.router,
    prefix="/crm/instagram",
    tags=["CRM Instagram"],
)

# CRM Instagram Messages Inbox
api_router.include_router(
    crm_messages.router,
    prefix="/messages",
    tags=["CRM Messages"],
)

# Instagram Webhooks
api_router.include_router(
    webhooks.router,
    prefix="/webhooks",
    tags=["Webhooks"],
)

# Automation
api_router.include_router(
    automation.router,
    prefix="/automation",
    tags=["Automation"],
)

# Leads
api_router.include_router(
    leads.router,
    prefix="/leads",
    tags=["Leads"],
)

# Properties and Inventory
api_router.include_router(
    properties.router,
    prefix="/properties",
    tags=["Properties"],
)

# Authentication
api_router.include_router(
    auth.router,
    prefix="/auth",
    tags=["Authentication"],
)
# Quotations
api_router.include_router(
    quotations.router,
    prefix="/quotations",
    tags=["Quotations"],
)