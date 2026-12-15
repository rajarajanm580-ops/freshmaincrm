
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import json
import textwrap
import re

from fastapi import APIRouter, Request, HTTPException, Query
from fastapi.responses import PlainTextResponse
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.security import verify_meta_signature

from app.services.instagram_message_storage import save_instagram_message
from app.services.comment_processor import comment_processor
from app.services.private_reply import private_reply_service
from app.services.instagram import instagram_service
from app.services.event_store import event_store
from app.services.dm_processor import dm_processor
from app.services.ai_reply import ai_reply_service
from app.services.conversation_memory import conversation_memory
from app.services.conversation_flow import conversation_flow as conversation_flow_service
from app.services.lead_capture import lead_capture
from app.services.lead_repository import lead_repository
from app.services.database_knowledge import database_knowledge
from app.services.property_requirements import property_requirements_mapper
from app.services.real_estate_service import real_estate_service
from app.repositories.real_estate_repository import real_estate_repository
from app.services.site_visit_service import site_visit_service
from app.services.instagram_connection_service import instagram_connection_service


router = APIRouter()

DM_AUTO_REPLY_ENABLED = True
GALLERY_BATCH_SIZE = 2

STATE_WELCOME = "awaiting_business_type"
STATE_REAL_ESTATE = "awaiting_real_estate_category"
STATE_REQUIREMENTS = "collecting_requirements"
STATE_COMPLETED = "requirements_completed"
STATE_SITE_VISIT_DATE = "awaiting_site_visit_date"
STATE_SITE_VISIT_SLOT = "awaiting_site_visit_slot"
STATE_SITE_VISIT_DATETIME = "awaiting_site_visit_datetime"
STATE_NATURAL_PROPERTY_ENQUIRY = "collecting_natural_property_enquiry"

GREETING_WORDS = {
    "hi", "hello", "hey", "start",
    "good morning", "good afternoon", "good evening",
}

WELCOME_MESSAGE = (
    "👋 Welcome to our Real Estate Services!\n\n"
    "Looking for your dream property? 🏡\n\n"
    "We can help you explore:\n"
    "• Residential Plots\n"
    "• Apartments\n"
    "• Villas\n"
    "• Individual Houses\n"
    "• Commercial Properties\n\n"
    "Tap the REAL ESTATE button below to explore our services."
)

WELCOME_BUTTONS = [
    {"title": "Real Estate", "payload": "SELECT_REAL_ESTATE"}
]

REAL_ESTATE_CATEGORIES = [
    ("Residential Plots", "REAL_ESTATE_RESIDENTIAL_PLOTS"),
    ("Apartments", "REAL_ESTATE_APARTMENTS"),
    ("Villas", "REAL_ESTATE_VILLAS"),
    ("Individual Houses", "REAL_ESTATE_INDIVIDUAL_HOUSES"),
    ("Commercial Props", "REAL_ESTATE_COMMERCIAL"),
]

SERVICE_CODES = {
    "REAL_ESTATE_RESIDENTIAL_PLOTS": "REAL_ESTATE_RESIDENTIAL_PLOTS",
    "REAL_ESTATE_APARTMENTS": "REAL_ESTATE_APARTMENTS",
    "REAL_ESTATE_VILLAS": "REAL_ESTATE_VILLAS",
    "REAL_ESTATE_INDIVIDUAL_HOUSES": "REAL_ESTATE_INDIVIDUAL_HOUSES",
    "REAL_ESTATE_COMMERCIAL": "REAL_ESTATE_COMMERCIAL",
}

PROPERTY_TYPE_SERVICE_CODES = {
    "RESIDENTIAL_PLOT": "REAL_ESTATE_RESIDENTIAL_PLOTS",
    "APARTMENT": "REAL_ESTATE_APARTMENTS",
    "VILLA": "REAL_ESTATE_VILLAS",
    "INDIVIDUAL_HOUSE": "REAL_ESTATE_INDIVIDUAL_HOUSES",
    "COMMERCIAL": "REAL_ESTATE_COMMERCIAL",
    "COMMERCIAL_PROPERTY": "REAL_ESTATE_COMMERCIAL",
}


# ============================================================
# TENANT / INSTAGRAM HELPERS
# ============================================================

def is_allowed_dm_recipient(customer_id, instagram_account_id):
    return (
        bool(customer_id)
        and bool(instagram_account_id)
        and str(customer_id) != str(instagram_account_id)
    )


async def resolve_instagram_company_id(instagram_account_id):
    if not instagram_account_id:
        return None

    try:
        connection = await run_in_threadpool(
            instagram_connection_service.get_connection_for_instagram_account,
            str(instagram_account_id),
        )

        if (
            connection
            and connection.is_active
            and connection.company_id
        ):
            return int(connection.company_id)

    except Exception as error:
        print("Instagram company lookup failed:", str(error))

    return None


async def get_instagram_tenant_context(instagram_account_id):
    if not instagram_account_id:
        return None

    account_id = str(instagram_account_id)
    company_id = await resolve_instagram_company_id(account_id)

    if not company_id:
        return None

    try:
        access_token = await run_in_threadpool(
            instagram_connection_service.get_access_token,
            company_id,
            account_id,
        )
    except Exception as error:
        print("Instagram token lookup failed:", str(error))
        return None

    if not access_token:
        return None

    return {
        "company_id": company_id,
        "instagram_account_id": account_id,
        "access_token": access_token,
    }


async def get_instagram_customer_profile(customer_id, tenant):
    try:
        profile = await instagram_service.get_user_profile(
            str(customer_id),
            access_token=tenant["access_token"],
        )

        return {
            "customer_name": profile.get("name"),
            "customer_username": profile.get("username"),
        }

    except Exception as error:
        print(
            "Instagram customer profile lookup failed:",
            str(error),
        )

        return {
            "customer_name": None,
            "customer_username": None,
        }


def make_one_line_reply(message):
    return " ".join(str(message or "").split()).strip()


def short_title(value):
    value = str(value or "").strip()
    return value if len(value) <= 20 else value[:19].rstrip() + "…"


def get_property_value(property_obj, *keys):
    for key in keys:
        if isinstance(property_obj, dict):
            value = property_obj.get(key)
        else:
            value = getattr(property_obj, key, None)

        if value is not None:
            return value

    return None


def get_property_identity(property_obj):
    property_id = get_property_value(property_obj, "id", "property_id")
    property_name = get_property_value(
        property_obj, "name", "property_name", "title", "unit_name"
    )

    if property_id is None or not property_name:
        return None

    return {"id": str(property_id), "name": str(property_name)}


def append_property_broker_details(message, booking):
    details = []

    if booking.get("broker_name"):
        details.append(f"Broker: {booking['broker_name']}")

    if booking.get("broker_phone"):
        details.append(f"Broker phone: {booking['broker_phone']}")

    if booking.get("broker_location"):
        details.append(f"Broker location: {booking['broker_location']}")

    if booking.get("property_address"):
        details.append(f"Property address: {booking['property_address']}")

    if booking.get("map_location_url"):
        details.append(f"Google Maps: {booking['map_location_url']}")

    if not details:
        return message

    return message + "\n\nSite-visit contact details:\n" + "\n".join(details)


async def get_company_context(company_id, customer_id):
    return await run_in_threadpool(
        conversation_flow_service.get_context,
        int(company_id),
        str(customer_id),
    )


async def set_company_context(company_id, customer_id, context, state=None):
    return await run_in_threadpool(
        conversation_flow_service.set_context,
        int(company_id),
        str(customer_id),
        context,
        state,
    )


async def get_company_state(company_id, customer_id):
    return await run_in_threadpool(
        conversation_flow_service.get_state,
        int(company_id),
        str(customer_id),
    )


async def set_company_state(company_id, customer_id, state):
    return await run_in_threadpool(
        conversation_flow_service.set_state,
        int(company_id),
        str(customer_id),
        state,
    )


async def clear_company_state(company_id, customer_id):
    return await run_in_threadpool(
        conversation_flow_service.clear_state,
        int(company_id),
        str(customer_id),
    )


async def get_history(company_id, customer_id):
    return await run_in_threadpool(
        conversation_memory.get_history,
        int(company_id),
        str(customer_id),
    )


async def add_history_message(company_id, customer_id, role, content, account_id):
    return await run_in_threadpool(
        conversation_memory.add_message,
        int(company_id),
        str(customer_id),
        role,
        content,
        str(account_id),
    )


async def claim_event(company_id, event_type, event_id):
    """Atomically claim a webhook event before running any automation."""
    return await run_in_threadpool(
        event_store.claim,
        int(company_id),
        str(event_type),
        str(event_id),
    )


async def mark_event_processed(company_id, event_type, event_id):
    return await run_in_threadpool(
        event_store.complete,
        int(company_id),
        str(event_type),
        str(event_id),
    )


async def mark_event_failed(company_id, event_type, event_id, error):
    return await run_in_threadpool(
        event_store.fail,
        int(company_id),
        str(event_type),
        str(event_id),
        str(error),
    )


# ============================================================
# DATE / QUESTION HELPERS
# ============================================================

def parse_site_visit_date(value):
    value = str(value or "").strip()

    for date_format in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(value, date_format).date()
            break
        except ValueError:
            parsed = None

    if parsed is None:
        raise ValueError(
            "Please enter the date in DD-MM-YYYY format. Example: 28-12-2026"
        )

    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()

    if parsed < today:
        raise ValueError("Please choose today or a future date.")

    return parsed


def parse_site_visit_datetime(value):
    value = str(value or "").strip()

    formats = (
        "%d-%m-%Y %H:%M",
        "%d/%m/%Y %H:%M",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M",
        "%d-%m-%Y %I:%M %p",
        "%d/%m/%Y %I:%M %p",
    )

    parsed = None

    for date_format in formats:
        try:
            parsed = datetime.strptime(value, date_format)
            break
        except ValueError:
            continue

    if parsed is None:
        raise ValueError(
            "Please enter date and time as DD-MM-YYYY HH:MM."
        )

    parsed = parsed.replace(tzinfo=ZoneInfo("Asia/Kolkata"))

    if parsed <= datetime.now(ZoneInfo("Asia/Kolkata")):
        raise ValueError("Please choose a future date and time.")

    return parsed


def normalize_question_options(question):
    options = question.get("options") or []

    if isinstance(options, str):
        try:
            options = json.loads(options)
        except (ValueError, TypeError):
            options = []

    if isinstance(options, dict):
        options = list(options.values())

    if not isinstance(options, list):
        return []

    result = []

    for option in options:
        if option is not None and str(option).strip():
            result.append(str(option).strip())

    return list(dict.fromkeys(result))


def split_instagram_text(message, max_length=900):
    message = str(message or "").strip()

    if not message:
        return []

    chunks = []
    current = ""

    for paragraph in message.splitlines():
        paragraph = paragraph.strip()

        if not paragraph:
            continue

        for line in textwrap.wrap(
            paragraph,
            width=max_length,
            break_long_words=True,
            break_on_hyphens=False,
        ):
            candidate = current + "\n" + line if current else line

            if len(candidate) <= max_length:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                current = line

    if current:
        chunks.append(current)

    return chunks


def extract_postbacks(data):
    results = []

    for entry in data.get("entry", []):
        account_id = entry.get("id")

        for event in entry.get("messaging", []):
            sender_id = event.get("sender", {}).get("id")
            recipient_id = event.get("recipient", {}).get("id")

            postback = event.get("postback")

            if postback:
                results.append({
                    "account_id": account_id or recipient_id,
                    "sender_id": sender_id,
                    "recipient_id": recipient_id,
                    "payload": postback.get("payload"),
                    "title": postback.get("title"),
                    "message_id": None,
                    "event_type": "postback",
                    "timestamp": event.get("timestamp"),
                })
                continue

            message = event.get("message") or {}
            quick_reply = message.get("quick_reply")

            if quick_reply:
                results.append({
                    "account_id": account_id or recipient_id,
                    "sender_id": sender_id,
                    "recipient_id": recipient_id,
                    "payload": quick_reply.get("payload"),
                    "title": message.get("text"),
                    "message_id": message.get("mid"),
                    "event_type": "quick_reply",
                    "timestamp": event.get("timestamp"),
                })

    return results


def get_category_name(payload):
    for title, category_payload in REAL_ESTATE_CATEGORIES:
        if payload == category_payload:
            return title
    return None


async def get_company_services(company_id):
    return await run_in_threadpool(
        database_knowledge.get_approved_services,
        int(company_id),
    )


async def get_company_service(company_id, service_code):
    services = await get_company_services(company_id)

    for service in services:
        if str(service.get("code", "")).strip().upper() == str(service_code).upper():
            return service

    return None


async def is_company_property_service(company_id, service_id):
    services = await get_company_services(company_id)

    for service in services:
        if str(service.get("id")) == str(service_id):
            return str(service.get("code", "")).startswith("REAL_ESTATE_")

    return False


async def enrich_company_questions(company_id, questions):
    if not isinstance(questions, list):
        return []

    districts = await run_in_threadpool(
        database_knowledge.get_company_districts,
        int(company_id),
    )
    districts = [
        str(value).strip()
        for value in (districts or [])
        if value is not None and str(value).strip()
    ]

    for question in questions:
        if str(question.get("question_key", "")).strip().casefold() != "location":
            continue

        existing = normalize_question_options(question)
        combined = list(districts)

        for option in existing:
            if option.casefold() in {"flexible location", "other"}:
                if not any(item.casefold() == option.casefold() for item in combined):
                    combined.append(option)

        if not any(item.casefold() == "flexible location" for item in combined):
            combined.append("Flexible location")
        if not any(item.casefold() == "other" for item in combined):
            combined.append("Other")

        question["options"] = combined

    return questions


async def get_company_services(company_id):
    return await run_in_threadpool(
        database_knowledge.get_approved_services,
        int(company_id),
    )


async def get_company_service(company_id, service_code):
    services = await get_company_services(company_id)

    for service in services:
        if str(service.get("code", "")).strip().upper() == str(service_code).upper():
            return service

    return None


async def is_company_property_service(company_id, service_id):
    services = await get_company_services(company_id)

    for service in services:
        if str(service.get("id")) == str(service_id):
            return str(service.get("code", "")).startswith("REAL_ESTATE_")

    return False


# ============================================================
# OUTBOUND INSTAGRAM DELIVERY
# ============================================================

async def deliver_text_dm(customer_id, message, planned_actions, tenant=None):
    if not tenant:
        return "instagram_tenant_context_missing"

    if not DM_AUTO_REPLY_ENABLED:
        return "auto_reply_disabled"

    account_id = tenant["instagram_account_id"]

    if not is_allowed_dm_recipient(customer_id, account_id):
        return "invalid_dm_recipient"

    try:
        response = await instagram_service.send_direct_message(
            recipient_id=str(customer_id),
            message=str(message),
            access_token=tenant["access_token"],
            instagram_account_id=account_id,
        )

        planned_actions.append({
            "action": "send_direct_message",
            "company_id": tenant["company_id"],
            "delivery_status": "sent",
            "response": response,
        })

        return "sent"

    except Exception as error:
        print("Instagram text DM failed:", str(error))
        planned_actions.append({
            "action": "send_direct_message",
            "company_id": tenant["company_id"],
            "delivery_status": "failed",
            "error": str(error),
        })
        return "failed"


async def deliver_long_text_dm(customer_id, message, planned_actions, tenant=None):
    chunks = split_instagram_text(message)

    if not chunks:
        return "empty_message"

    for index, chunk in enumerate(chunks, start=1):
        status = await deliver_text_dm(
            customer_id, chunk, planned_actions, tenant=tenant
        )

        if status != "sent":
            return status

        planned_actions.append({
            "action": "long_text_chunk",
            "company_id": tenant["company_id"],
            "chunk": index,
            "total_chunks": len(chunks),
            "delivery_status": status,
        })

    return "sent"


async def deliver_button_menu(
    customer_id, message, buttons, planned_actions, tenant=None
):
    if not tenant:
        return "instagram_tenant_context_missing"

    if not DM_AUTO_REPLY_ENABLED:
        return "auto_reply_disabled"

    account_id = tenant["instagram_account_id"]

    if not is_allowed_dm_recipient(customer_id, account_id):
        return "invalid_dm_recipient"

    try:
        response = await instagram_service.send_button_template(
            recipient_id=str(customer_id),
            message=message,
            buttons=buttons,
            access_token=tenant["access_token"],
            instagram_account_id=account_id,
        )

        planned_actions.append({
            "action": "send_button_template",
            "company_id": tenant["company_id"],
            "buttons": buttons,
            "delivery_status": "sent",
            "response": response,
        })

        return "sent"

    except Exception as error:
        print("Instagram button menu failed:", str(error))
        planned_actions.append({
            "action": "send_button_template",
            "company_id": tenant["company_id"],
            "delivery_status": "failed",
            "error": str(error),
        })
        return "failed"


async def deliver_welcome_menu(customer_id, planned_actions, tenant=None):
    """Send the welcome button, with a text fallback if Meta rejects it."""
    status = await deliver_button_menu(
        customer_id,
        WELCOME_MESSAGE,
        WELCOME_BUTTONS,
        planned_actions,
        tenant=tenant,
    )

    if status == "sent":
        return status

    fallback_message = (
        WELCOME_MESSAGE
        + "\n\nIf the Real Estate button is not visible, "
        "reply REAL ESTATE to continue."
    )
    fallback_status = await deliver_text_dm(
        customer_id,
        fallback_message,
        planned_actions,
        tenant=tenant,
    )
    planned_actions.append({
        "action": "welcome_button_fallback",
        "button_delivery_status": status,
        "text_fallback_status": fallback_status,
    })
    return fallback_status


def is_greeting_message(message):
    """Recognize greetings with punctuation, without swallowing real enquiries."""
    normalized = re.sub(r"[^\w\s]", "", str(message or "").casefold())
    normalized = " ".join(normalized.split())
    greeting_phrases = GREETING_WORDS | {
        "hi there", "hello there", "hey there", "good day",
        "hii", "hiii", "heyy", "hellooo",
    }
    return normalized in greeting_phrases


async def deliver_quick_reply_menu(
    customer_id, message, quick_replies, planned_actions, tenant=None
):
    if not quick_replies:
        return await deliver_text_dm(
            customer_id, message, planned_actions, tenant=tenant
        )

    if not tenant:
        return "instagram_tenant_context_missing"

    if not DM_AUTO_REPLY_ENABLED:
        return "auto_reply_disabled"

    account_id = tenant["instagram_account_id"]

    if not is_allowed_dm_recipient(customer_id, account_id):
        return "invalid_dm_recipient"

    try:
        response = await instagram_service.send_quick_replies(
            recipient_id=str(customer_id),
            message=message,
            quick_replies=quick_replies,
            access_token=tenant["access_token"],
            instagram_account_id=account_id,
        )

        planned_actions.append({
            "action": "send_quick_replies",
            "company_id": tenant["company_id"],
            "quick_replies": quick_replies,
            "delivery_status": "sent",
            "response": response,
        })

        return "sent"

    except Exception as error:
        print("Instagram quick reply failed:", str(error))
        planned_actions.append({
            "action": "send_quick_replies",
            "company_id": tenant["company_id"],
            "delivery_status": "failed",
            "error": str(error),
        })
        return "failed"


# ============================================================
# CATEGORY MENUS
# ============================================================

async def deliver_category_menus(
    customer_id, heading, categories, planned_actions, tenant=None
):
    first = [
        {"title": title, "payload": payload}
        for title, payload in categories[:3]
    ]
    second = [
        {"title": title, "payload": payload}
        for title, payload in categories[3:]
    ]

    status = await deliver_button_menu(
        customer_id, heading, first, planned_actions, tenant=tenant
    )

    if status != "sent":
        return status

    if second:
        status = await deliver_button_menu(
            customer_id,
            "More services:",
            second,
            planned_actions,
            tenant=tenant,
        )

    return status


async def resend_current_menu(
    customer_id, current_state, planned_actions, tenant=None
):
    if current_state == STATE_REAL_ESTATE:
        return await deliver_category_menus(
            customer_id,
            "🏡 Choose your real estate service:",
            REAL_ESTATE_CATEGORIES,
            planned_actions,
            tenant=tenant,
        )

    return await deliver_welcome_menu(
        customer_id, planned_actions, tenant=tenant
    )


# ============================================================
# PROPERTY SEARCH / PROPERTY PAGE
# ============================================================

def build_property_buttons(properties, start_index=0):
    remaining = len(properties) - start_index

    if remaining <= 0:
        return [], start_index

    count = 2 if remaining > 3 else min(3, remaining)
    page = properties[start_index:start_index + count]
    buttons = []

    for property_obj in page:
        identity = get_property_identity(property_obj)

        if identity:
            buttons.append({
                "title": short_title(identity["name"]),
                "payload": f"SFPROP|SELECT|{identity['id']}",
            })

    next_index = start_index + count

    if next_index < len(properties):
        buttons.append({
            "title": "More options",
            "payload": "SFPROP|MORE",
        })

    return buttons, next_index


def build_property_page_message(properties):
    message = (
        "Here are properties matching your requirements:\n\n"
        + real_estate_service.format_property_message(properties)
    )

    has_demo_listing = any(
        bool(get_property_value(item, "is_demo"))
        for item in (properties or [])
    )

    if has_demo_listing:
        message += (
            "\n\nPlease note: listings marked as demo are illustrative "
            "and must not be treated as confirmed offers."
        )
    else:
        message += (
            "\n\nPlease confirm the latest price and availability with "
            "our team before making a decision."
        )

    return message + "\n\nSelect a property below to view photos or continue."


async def deliver_property_page(
    customer_id,
    properties,
    context,
    planned_actions,
    start_index=0,
    tenant=None,
):
    if not tenant:
        return "instagram_tenant_context_missing"

    company_id = tenant["company_id"]

    if not properties:
        return await deliver_text_dm(
            customer_id,
            "No matching demo properties were found.",
            planned_actions,
            tenant=tenant,
        )

    saved_properties = []

    for item in properties:
        identity = get_property_identity(item)

        if not identity:
            continue

        if isinstance(item, dict):
            saved = dict(item)
        else:
            saved = {
                "photo_urls": get_property_value(item, "photo_urls") or [],
                "is_demo": get_property_value(item, "is_demo"),
            }

        saved["id"] = identity["id"]
        saved["name"] = identity["name"]
        saved_properties.append(saved)

    context["matched_properties"] = saved_properties
    context["property_page_start"] = start_index

    buttons, next_index = build_property_buttons(properties, start_index)
    context["property_page_next_start"] = next_index

    await set_company_context(
        company_id, customer_id, context, STATE_COMPLETED
    )

    page = properties[start_index:next_index]
    status = await deliver_long_text_dm(
        customer_id,
        build_property_page_message(page),
        planned_actions,
        tenant=tenant,
    )

    if status != "sent":
        return status

    # Send up to two preview photos automatically so customers see visual
    # results immediately. The selected-property gallery remains available.
    preview_images = []
    for item in page:
        raw_urls = get_property_value(item, "photo_urls") or []
        if isinstance(raw_urls, str):
            raw_urls = [raw_urls]

        for image_url in raw_urls:
            if (
                isinstance(image_url, str)
                and image_url.strip().startswith("https://")
            ):
                preview_images.append((
                    image_url.strip(),
                    get_property_value(item, "name", "property_name") or "this property",
                    bool(get_property_value(item, "is_demo")),
                ))
                if len(preview_images) >= 2:
                    break

        if len(preview_images) >= 2:
            break

    if preview_images:
        preview_names = list(dict.fromkeys(item[1] for item in preview_images))
        preview_label = ", ".join(preview_names)
        if any(item[2] for item in preview_images):
            preview_message = (
                f"Here are sample preview images for {preview_label}. "
                "Demo images are illustrative and may not show the actual property."
            )
        else:
            preview_message = f"Here are the available property photos for {preview_label}."

        preview_status = await deliver_text_dm(
            customer_id,
            preview_message,
            planned_actions,
            tenant=tenant,
        )

        if preview_status == "sent":
            account_id = tenant["instagram_account_id"]
            if is_allowed_dm_recipient(customer_id, account_id):
                for image_url, property_name, is_demo in preview_images:
                    try:
                        response = await instagram_service.send_image(
                            recipient_id=str(customer_id),
                            image_url=image_url,
                            access_token=tenant["access_token"],
                            instagram_account_id=account_id,
                        )
                        planned_actions.append({
                            "action": "send_property_preview_image",
                            "company_id": company_id,
                            "property_name": property_name,
                            "is_demo": is_demo,
                            "delivery_status": "sent",
                            "response": response,
                        })
                    except Exception as error:
                        print("Instagram property preview image failed:", str(error))
                        planned_actions.append({
                            "action": "send_property_preview_image",
                            "company_id": company_id,
                            "property_name": property_name,
                            "delivery_status": "failed",
                            "error": str(error),
                        })
            else:
                planned_actions.append({
                    "action": "send_property_preview_image",
                    "company_id": company_id,
                    "delivery_status": "invalid_dm_recipient",
                })

    if not buttons:
        return status

    return await deliver_button_menu(
        customer_id,
        "Please select one of the properties listed above:",
        buttons,
        planned_actions,
        tenant=tenant,
    )


# ============================================================
# NATURAL LANGUAGE PROPERTY ENQUIRIES
# ============================================================

def _normalise_natural_districts(value):
    if isinstance(value, str):
        value = [value]

    if not isinstance(value, (list, tuple, set)):
        return []

    result = []
    seen = set()

    for district in value:
        if not isinstance(district, str):
            continue

        cleaned = district.strip()
        key = cleaned.casefold()

        if cleaned and key not in seen:
            result.append(cleaned)
            seen.add(key)

    return result


def _merge_natural_property_requirements(previous, extracted):
    previous = previous or {}
    extracted = extracted or {}
    merged = dict(previous)

    for field in (
        "property_type",
        "min_budget",
        "max_budget",
        "min_area",
        "max_area",
        "bhk",
        "expected_timeline",
        "max_budget_exclusive",
    ):
        if extracted.get(field) is not None:
            merged[field] = extracted[field]

    old_districts = _normalise_natural_districts(
        previous.get("districts")
    )
    new_districts = _normalise_natural_districts(
        extracted.get("districts")
    )

    if extracted.get("flexible_location") is True:
        merged["districts"] = []
        merged["district"] = None
        merged["preferred_location"] = None
        merged["flexible_location"] = True

    elif new_districts:
        merged["districts"] = list(dict.fromkeys(old_districts + new_districts))
        merged["district"] = (
            merged["districts"][0]
            if len(merged["districts"]) == 1 else None
        )
        merged["flexible_location"] = False

    else:
        merged["districts"] = old_districts
        merged["flexible_location"] = bool(
            previous.get("flexible_location", False)
        )

    exact_area = extracted.get("exact_area_sqft")

    if exact_area is not None:
        merged["min_area"] = exact_area
        merged["max_area"] = exact_area

    return merged


def _get_price_number(property_obj):
    value = get_property_value(property_obj, "total_price")

    if value is None:
        return None

    try:
        return float(
            str(value).replace(",", "").replace("₹", "").strip()
        )
    except (ValueError, TypeError):
        return None


async def handle_natural_property_enquiry(
    customer_id,
    message_text,
    history,
    context,
    planned_actions,
    company_id,
    tenant,
):
    previous_filters = context.get("property_filters") or {}

    try:
        extracted = await run_in_threadpool(
            ai_reply_service.interpret_property_enquiry,
            message_text,
            history,
            previous_filters,
            company_id=company_id,
        )
    except Exception as error:
        print("Property enquiry interpretation failed:", str(error))
        return (
            True,
            "failed",
            "Sorry, I couldn't understand that enquiry. "
            "Could you describe the property you need?",
            "not_sent",
        )

    if not isinstance(extracted, dict):
        return (
            True,
            "failed",
            "Could you tell me what type of property you are looking for?",
            "not_sent",
        )

    intent = extracted.get("intent")

    if intent in {"not_property_enquiry", "unclear"}:
        return False, None, None, None

    if extracted.get("unsupported_locations"):
        locations = ", ".join(
            str(value) for value in extracted["unsupported_locations"]
        )
        allowed = await run_in_threadpool(
            real_estate_repository.get_company_districts,
            company_id,
        )
        district_text = ", ".join(allowed) or "our available districts"

        return (
            True,
            "sent",
            f"{locations} is outside our current service locations. "
            f"We currently serve: {district_text}. Which district would you prefer?",
            None,
        )

    if intent == "property_comparison":
        properties = context.get("matched_properties") or []
        priced = [
            item for item in properties
            if _get_price_number(item) is not None
        ]

        if not priced:
            return (
                True,
                "sent",
                "I don't have confirmed prices to compare these properties.",
                None,
            )

        order = extracted.get("comparison_order") or "cheapest"

        try:
            rank = max(1, int(extracted.get("comparison_rank") or 1))
        except (ValueError, TypeError):
            rank = 1

        ranked = sorted(
            priced,
            key=_get_price_number,
            reverse=(order == "most_expensive"),
        )

        if rank > len(ranked):
            return (
                True,
                "sent",
                f"I found only {len(ranked)} matching properties with prices.",
                None,
            )

        status = await deliver_property_page(
            customer_id,
            [ranked[rank - 1]],
            context,
            planned_actions,
            tenant=tenant,
        )
        return True, status, None, None

    merged = _merge_natural_property_requirements(
        previous_filters, extracted
    )

    async def save_progress(state=STATE_NATURAL_PROPERTY_ENQUIRY):
        merged["natural_language_enquiry"] = True
        context["property_filters"] = merged
        context["natural_language_enquiry"] = True
        await set_company_context(
            company_id, customer_id, context, state
        )

    property_type = merged.get("property_type")

    if not property_type:
        await save_progress()
        return (
            True,
            "sent",
            "What type of property are you looking for: plot, apartment, villa, house or commercial property?",
            None,
        )

    service_code = PROPERTY_TYPE_SERVICE_CODES.get(property_type)
    company_service = (
        await get_company_service(company_id, service_code)
        if service_code else None
    )
    service_id = company_service.get("id") if company_service else None

    if not service_id:
        await save_progress()
        return (
            True,
            "sent",
            "Could you confirm the type of property you need?",
            None,
        )

    districts = merged.get("districts") or []
    flexible = merged.get("flexible_location", False)

    if not districts and not flexible:
        await save_progress()
        allowed = await run_in_threadpool(
            real_estate_repository.get_company_districts,
            company_id,
        )
        return (
            True,
            "sent",
            "Which district do you prefer: "
            + ", ".join(allowed)
            + "? You can also say Flexible location.",
            None,
        )

    merged["service_id"] = service_id
    merged["natural_language_enquiry"] = True
    context["property_filters"] = merged
    context["natural_language_enquiry"] = True

    try:
        properties = await run_in_threadpool(
            real_estate_service.find_properties_for_customer,
            company_id,
            merged,
        )
    except Exception as error:
        print("Property search failed:", str(error))
        return (
            True,
            "failed",
            "Sorry, I couldn't search the property inventory right now.",
            "not_sent",
        )

    if merged.get("max_budget_exclusive"):
        try:
            maximum = float(merged.get("max_budget"))
        except (ValueError, TypeError):
            maximum = None

        if maximum is not None:
            properties = [
                item for item in properties
                if (
                    _get_price_number(item) is not None
                    and _get_price_number(item) < maximum
                )
            ]

    if not properties:
        await set_company_context(
            company_id, customer_id, context, STATE_COMPLETED
        )
        return (
            True,
            "sent",
            real_estate_service.format_property_message(
                [], company_id=company_id
            ),
            None,
        )

    status = await deliver_property_page(
        customer_id,
        properties,
        context,
        planned_actions,
        tenant=tenant,
    )

    return True, status, None, None


async def process_natural_property_message(
    customer_id,
    message_text,
    history,
    planned_actions,
    context=None,
    company_id=None,
    tenant=None,
):
    if not company_id or not tenant:
        return False, None, None, None

    if context is None:
        context = await get_company_context(company_id, customer_id)

    context = context or {}

    handled, delivery_status, ai_reply, reply_status = (
        await handle_natural_property_enquiry(
            customer_id,
            message_text,
            history,
            context,
            planned_actions,
            company_id,
            tenant,
        )
    )

    if not handled:
        return False, None, None, None

    if ai_reply:
        delivery_status = await deliver_text_dm(
            customer_id,
            ai_reply,
            planned_actions,
            tenant=tenant,
        )

    return (
        True,
        delivery_status,
        ai_reply,
        reply_status or "natural_property_enquiry_processed",
    )


# ============================================================
# GUIDED QUESTION ENGINE
# ============================================================

def build_question_menu(question, context):
    question_id = question["id"]
    options = normalize_question_options(question)
    answer_type = str(question.get("answer_type", "SINGLE")).upper()

    replies = []

    for index, option in enumerate(options):
        if option.casefold() == "other":
            continue

        replies.append({
            "title": short_title(option),
            "payload": f"SFQ|{question_id}|OPT|{index}",
        })

    if question.get("allow_other", False):
        replies.append({
            "title": "Other",
            "payload": f"SFQ|{question_id}|OTHER",
        })

    if answer_type == "MULTIPLE":
        replies.append({
            "title": "Done",
            "payload": f"SFQ|{question_id}|DONE",
        })

    if context.get("current_question_index", 0) > 0:
        replies.append({"title": "Back", "payload": "SFQ|BACK"})

    if question.get("allow_skip", False):
        replies.append({
            "title": "Skip",
            "payload": f"SFQ|{question_id}|SKIP",
        })

    return replies[:13]


def get_question_prompt(question, context):
    prompt = question["question_text"]

    if str(question.get("answer_type", "SINGLE")).upper() == "MULTIPLE":
        selected = context.get("multi_selected", [])

        if selected:
            prompt += (
                f" Selected: {', '.join(selected)}. "
                "Choose more or tap Done."
            )

    return prompt


async def persist_guided_answers(
    company_id, customer_id, context, questions
):
    answers = context.get("answers", {})

    # Keep the existing LeadCapture API used by this project.
    lead = await run_in_threadpool(
        lead_capture.get_lead,
        customer_id,
        company_id,
    )

    if not isinstance(lead, dict):
        lead = {}

    lead["interested_service"] = context.get("service_name")

    requirements = []
    required_features = []

    for question in questions:
        key = question["question_key"]

        if key not in answers:
            continue

        answer = answers[key]
        field = question.get("answer_field")

        if field == "requirements":
            requirements.append(
                f'{question["question_text"]}: {answer}'
            )

        elif field == "required_features":
            values = answer if isinstance(answer, list) else [answer]
            required_features.extend(
                str(value) for value in values if value
            )

        elif field in {
            "budget",
            "preferred_location",
            "contact_number",
            "current_crm",
            "expected_timeline",
        }:
            lead[field] = (
                ", ".join(answer)
                if isinstance(answer, list)
                else str(answer)
            )

        elif field in {"team_size", "daily_enquiries"}:
            if str(answer).strip().isdigit():
                lead[field] = int(answer)
            else:
                requirements.append(
                    f'{question["question_text"]}: {answer}'
                )

        elif field:
            requirements.append(
                f'{question["question_text"]}: {answer}'
            )

    lead["requirements"] = requirements
    lead["required_features"] = list(dict.fromkeys(required_features))

    await run_in_threadpool(
        lead_repository.save_lead,
        lead,
        company_id,
    )

    service_id = context.get("service_id")

    if await is_company_property_service(company_id, service_id):
        context["property_filters"] = (
            property_requirements_mapper.map_answers(
                service_id, answers
            )
        )

    await set_company_context(
        company_id, customer_id, context, STATE_REQUIREMENTS
    )


async def show_current_question(
    company_id, customer_id, context, planned_actions, tenant
):
    questions = await run_in_threadpool(
        database_knowledge.get_questions_for_service,
        company_id,
        context.get("service_id"),
    )
    questions = await enrich_company_questions(company_id, questions)

    index = context.get("current_question_index", 0)

    if index >= len(questions):
        context["awaiting_other"] = False
        context["multi_selected"] = []
        context["current_question_id"] = None

        await set_company_context(
            company_id, customer_id, context, STATE_REQUIREMENTS
        )

        status = await deliver_quick_reply_menu(
            customer_id,
            "Thank you! I've saved your requirements. "
            "Would you like to see suitable options or request a quotation?",
            [
                {"title": "See options", "payload": "SFNEXT|OPTIONS"},
                {"title": "Request quote", "payload": "SFNEXT|QUOTE"},
                {"title": "Start over", "payload": "SFNEXT|RESTART"},
            ],
            planned_actions,
            tenant=tenant,
        )

        if status == "sent":
            await set_company_context(
                company_id, customer_id, context, STATE_COMPLETED
            )

        return status

    question = questions[index]

    context["current_question_index"] = index
    context["current_question_id"] = question["id"]
    context["awaiting_other"] = False

    await set_company_context(
        company_id, customer_id, context, STATE_REQUIREMENTS
    )

    return await deliver_quick_reply_menu(
        customer_id,
        get_question_prompt(question, context),
        build_question_menu(question, context),
        planned_actions,
        tenant=tenant,
    )


async def advance_question(
    company_id, customer_id, context, planned_actions, tenant
):
    context["current_question_index"] = (
        context.get("current_question_index", 0) + 1
    )
    context["multi_selected"] = []
    context["awaiting_other"] = False

    return await show_current_question(
        company_id, customer_id, context, planned_actions, tenant
    )


async def start_service_questions(
    company_id, customer_id, payload, planned_actions, tenant
):
    service_code = SERVICE_CODES.get(payload)
    service = (
        await get_company_service(company_id, service_code)
        if service_code else None
    )

    if not service:
        return "unknown_service_for_company"

    service_id = int(service["id"])
    service_name = str(service.get("name") or get_category_name(payload))

    questions = await run_in_threadpool(
        database_knowledge.get_questions_for_service,
        company_id,
        service_id,
    )
    questions = await enrich_company_questions(company_id, questions)

    if not questions:
        return await deliver_text_dm(
            customer_id,
            "Sorry, I couldn't load the questions for this service. Please try again later.",
            planned_actions,
            tenant=tenant,
        )

    await run_in_threadpool(
        lead_capture.update_lead,
        customer_id,
        "interested_service",
        service_name,
        company_id,
    )

    context = {
        "service_id": service_id,
        "service_name": service_name,
        "current_question_index": 0,
        "current_question_id": questions[0]["id"],
        "answers": {},
        "multi_selected": [],
        "awaiting_other": False,
    }

    await set_company_context(
        company_id, customer_id, context, STATE_REQUIREMENTS
    )

    return await show_current_question(
        company_id, customer_id, context, planned_actions, tenant
    )


async def handle_question_payload(
    company_id, customer_id, payload, planned_actions, tenant
):
    context = await get_company_context(company_id, customer_id)

    if not context or not context.get("service_id"):
        return "missing_conversation_context"

    questions = await run_in_threadpool(
        database_knowledge.get_questions_for_service,
        company_id,
        context["service_id"],
    )
    questions = await enrich_company_questions(company_id, questions)

    index = context.get("current_question_index", 0)
    parts = payload.split("|")

    if payload == "SFQ|BACK":
        if index <= 0:
            return "already_at_first_question"

        context["current_question_index"] = index - 1
        context["multi_selected"] = []
        context["awaiting_other"] = False

        return await show_current_question(
            company_id, customer_id, context, planned_actions, tenant
        )

    if len(parts) < 3 or parts[0] != "SFQ":
        return "invalid_question_payload"

    try:
        question_id = int(parts[1])
    except (ValueError, TypeError):
        return "invalid_question_id"

    question_index = next(
        (
            i for i, item in enumerate(questions)
            if int(item["id"]) == question_id
        ),
        None,
    )

    if question_index is None:
        return "question_not_found"

    saved_id = context.get("current_question_id")

    if saved_id is not None and str(saved_id) != str(question_id):
        return "stale_question_selection"

    index = question_index
    context["current_question_index"] = index
    question = questions[index]
    action = parts[2]

    if action == "OTHER":
        if not question.get("allow_other", False):
            return "other_not_allowed"

        context["awaiting_other"] = True
        await set_company_context(
            company_id, customer_id, context, STATE_REQUIREMENTS
        )

        return await deliver_text_dm(
            customer_id,
            "Please type your answer.",
            planned_actions,
            tenant=tenant,
        )

    if action == "SKIP":
        if not question.get("allow_skip", False):
            return "skip_not_allowed"

        return await advance_question(
            company_id, customer_id, context, planned_actions, tenant
        )

    if action == "DONE":
        if str(question.get("answer_type", "SINGLE")).upper() != "MULTIPLE":
            return "done_not_valid_for_question"

        selected = context.get("multi_selected", [])

        if not selected:
            return await show_current_question(
                company_id, customer_id, context, planned_actions, tenant
            )

        context.setdefault("answers", {})[question["question_key"]] = selected

        await persist_guided_answers(
            company_id, customer_id, context, questions
        )

        return await advance_question(
            company_id, customer_id, context, planned_actions, tenant
        )

    if action == "OPT" and len(parts) == 4:
        try:
            option_index = int(parts[3])
        except ValueError:
            return "invalid_option_index"

        options = normalize_question_options(question)

        if option_index < 0 or option_index >= len(options):
            return "option_not_found"

        selected_option = options[option_index]

        if selected_option.casefold() == "other":
            if not question.get("allow_other", False):
                return "other_not_allowed"

            context["awaiting_other"] = True
            await set_company_context(
                company_id, customer_id, context, STATE_REQUIREMENTS
            )

            return await deliver_text_dm(
                customer_id,
                "Please type your answer.",
                planned_actions,
                tenant=tenant,
            )

        if str(question.get("answer_type", "SINGLE")).upper() == "MULTIPLE":
            selected = context.get("multi_selected", [])

            if selected_option not in selected:
                selected.append(selected_option)

            context["multi_selected"] = selected

            await set_company_context(
                company_id, customer_id, context, STATE_REQUIREMENTS
            )

            return await show_current_question(
                company_id, customer_id, context, planned_actions, tenant
            )

        context.setdefault("answers", {})[
            question["question_key"]
        ] = selected_option

        await persist_guided_answers(
            company_id, customer_id, context, questions
        )

        return await advance_question(
            company_id, customer_id, context, planned_actions, tenant
        )

    return "unknown_question_action"


async def handle_requirement_text(
    company_id,
    customer_id,
    message_text,
    context,
    history,
    planned_actions,
    tenant,
):
    questions = await run_in_threadpool(
        database_knowledge.get_questions_for_service,
        company_id,
        context["service_id"],
    )
    questions = await enrich_company_questions(company_id, questions)

    index = context.get("current_question_index", 0)

    if index >= len(questions):
        return await show_current_question(
            company_id, customer_id, context, planned_actions, tenant
        )

    question = questions[index]
    answer_text = str(message_text or "").strip()
    options = normalize_question_options(question)

    matched = None

    if not context.get("awaiting_other"):
        matched = next(
            (
                option for option in options
                if option.casefold() == answer_text.casefold()
                and option.casefold() != "other"
            ),
            None,
        )

    if matched is not None:
        if str(question.get("answer_type", "SINGLE")).upper() == "MULTIPLE":
            selected = context.get("multi_selected", [])

            if matched not in selected:
                selected.append(matched)

            context["multi_selected"] = selected
            await set_company_context(
                company_id, customer_id, context, STATE_REQUIREMENTS
            )

            return await show_current_question(
                company_id, customer_id, context, planned_actions, tenant
            )

        context.setdefault("answers", {})[
            question["question_key"]
        ] = matched

        await persist_guided_answers(
            company_id, customer_id, context, questions
        )

        return await advance_question(
            company_id, customer_id, context, planned_actions, tenant
        )

    if (
        not context.get("awaiting_other")
        and answer_text.casefold() == "other"
    ):
        if question.get("allow_other", False):
            context["awaiting_other"] = True
            await set_company_context(
                company_id, customer_id, context, STATE_REQUIREMENTS
            )

            return await deliver_text_dm(
                customer_id,
                "Please type your answer.",
                planned_actions,
                tenant=tenant,
            )

        return await show_current_question(
            company_id, customer_id, context, planned_actions, tenant
        )

    interpretation = await run_in_threadpool(
        ai_reply_service.interpret_requirement_answer,
        answer_text,
        question,
        context.get("service_id"),
        context.get("answers", {}),
        company_id=company_id,
    )

    status = interpretation.get("status")
    reply = make_one_line_reply(
        interpretation.get("reply") or "Could you please clarify your answer?"
    )

    if status == "unrelated_question":
        answer = await run_in_threadpool(
            ai_reply_service.generate_reply,
            answer_text,
            history,
            customer_id,
            company_id=company_id,
        )
        answer = make_one_line_reply(answer)

        delivery = await deliver_text_dm(
            customer_id, answer, planned_actions, tenant=tenant
        )

        if delivery != "sent":
            return delivery

        return await show_current_question(
            company_id, customer_id, context, planned_actions, tenant
        )

    if status in {"unclear", "unsupported_location"}:
        delivery = await deliver_text_dm(
            customer_id, reply, planned_actions, tenant=tenant
        )

        if delivery != "sent":
            return delivery

        return await show_current_question(
            company_id, customer_id, context, planned_actions, tenant
        )

    if status != "answer":
        return await deliver_text_dm(
            customer_id,
            "I couldn't understand that answer. Could you please try again?",
            planned_actions,
            tenant=tenant,
        )

    selected = interpretation.get("selected_options") or []
    value = interpretation.get("value")

    valid_selected = [
        option for option in selected
        if isinstance(option, str) and option in options
    ]

    if len(valid_selected) != len(selected):
        return await deliver_text_dm(
            customer_id,
            "Please choose from the available options.",
            planned_actions,
            tenant=tenant,
        )

    answer_type = str(question.get("answer_type", "SINGLE")).upper()

    if answer_type == "MULTIPLE":
        current = context.get("multi_selected", [])

        for option in valid_selected:
            if option not in current:
                current.append(option)

        if isinstance(value, str) and value.strip():
            if not question.get("allow_other", False):
                return await deliver_text_dm(
                    customer_id,
                    "Please choose an available option or select Other.",
                    planned_actions,
                    tenant=tenant,
                )

            if value.strip() not in current:
                current.append(value.strip())

        if not current:
            return await deliver_text_dm(
                customer_id, reply, planned_actions, tenant=tenant
            )

        context["multi_selected"] = current
        await set_company_context(
            company_id, customer_id, context, STATE_REQUIREMENTS
        )

        return await show_current_question(
            company_id, customer_id, context, planned_actions, tenant
        )

    if len(valid_selected) > 1:
        return await deliver_text_dm(
            customer_id,
            "Please select one option for this question.",
            planned_actions,
            tenant=tenant,
        )

    if valid_selected:
        answer = valid_selected[0]
    elif isinstance(value, str) and value.strip():
        if options and not question.get("allow_other", False):
            return await deliver_text_dm(
                customer_id,
                "Please choose from the available options.",
                planned_actions,
                tenant=tenant,
            )
        answer = value.strip()
    else:
        return await deliver_text_dm(
            customer_id,
            "Could you please provide a little more detail?",
            planned_actions,
            tenant=tenant,
        )

    context.setdefault("answers", {})[question["question_key"]] = answer

    await persist_guided_answers(
        company_id, customer_id, context, questions
    )

    return await advance_question(
        company_id, customer_id, context, planned_actions, tenant
    )


# ============================================================
# PROPERTY GALLERY
# ============================================================

async def deliver_property_gallery(
    customer_id,
    context,
    planned_actions,
    start_index=0,
    tenant=None,
):
    if not tenant:
        return "instagram_tenant_context_missing"

    company_id = tenant["company_id"]
    selected = context.get("selected_property") or {}
    property_name = selected.get("name", "your selected property")

    raw_urls = selected.get("photo_urls") or []

    if isinstance(raw_urls, str):
        raw_urls = [raw_urls]

    photo_urls = [
        url.strip()
        for url in raw_urls
        if isinstance(url, str) and url.strip().startswith("https://")
    ]

    if not photo_urls:
        return await deliver_quick_reply_menu(
            customer_id,
            f"No demo photos are attached to {property_name} yet. "
            "You can still request a quotation or see other options.",
            [
                {"title": "Request quote", "payload": "SFPROP|QUOTE"},
                {"title": "See options", "payload": "SFPROP|MORE"},
            ],
            planned_actions,
            tenant=tenant,
        )

    if start_index >= len(photo_urls):
        return await deliver_quick_reply_menu(
            customer_id,
            "There are no more demo photos in this gallery.",
            [
                {"title": "Request quote", "payload": "SFPROP|QUOTE"},
                {"title": "See options", "payload": "SFPROP|MORE"},
            ],
            planned_actions,
            tenant=tenant,
        )

    disclaimer = (
        f"Here are illustrative demo images for {property_name}. "
        "These are sample images only, not actual photographs of this property. "
        "Actual photos, specifications, price and availability must be confirmed."
    )

    status = await deliver_text_dm(
        customer_id, disclaimer, planned_actions, tenant=tenant
    )

    if status != "sent":
        return status

    batch = photo_urls[start_index:start_index + GALLERY_BATCH_SIZE]
    account_id = tenant["instagram_account_id"]

    if not is_allowed_dm_recipient(customer_id, account_id):
        return "invalid_dm_recipient"

    sent_count = 0

    for image_url in batch:
        try:
            response = await instagram_service.send_image(
                recipient_id=str(customer_id),
                image_url=image_url,
                access_token=tenant["access_token"],
                instagram_account_id=account_id,
            )

            sent_count += 1
            planned_actions.append({
                "action": "send_gallery_image",
                "company_id": company_id,
                "delivery_status": "sent",
                "response": response,
            })

        except Exception as error:
            planned_actions.append({
                "action": "send_gallery_image",
                "company_id": company_id,
                "delivery_status": "failed",
                "error": str(error),
            })

    if sent_count == 0:
        return "failed"

    next_index = start_index + len(batch)
    context["gallery_index"] = next_index

    await set_company_context(
        company_id, customer_id, context, STATE_COMPLETED
    )

    replies = []

    if next_index < len(photo_urls):
        replies.append({
            "title": "View more photos",
            "payload": "SFPROP|MORE_PHOTOS",
        })

    replies.extend([
        {"title": "Request quote", "payload": "SFPROP|QUOTE"},
        {"title": "See options", "payload": "SFPROP|MORE"},
    ])

    return await deliver_quick_reply_menu(
        customer_id,
        "What would you like to do next?",
        replies,
        planned_actions,
        tenant=tenant,
    )


# ============================================================
# PROPERTY BUTTON ACTIONS
# ============================================================

async def handle_property_payload(
    customer_id,
    payload,
    planned_actions,
    company_id,
    tenant=None,
):
    if not tenant:
        return "instagram_tenant_context_missing"

    if int(company_id) != int(tenant["company_id"]):
        return "tenant_company_mismatch"

    company_id = int(tenant["company_id"])
    parts = payload.split("|")

    context = await get_company_context(company_id, customer_id)

    if not context:
        return "missing_conversation_context"

    if len(parts) == 3 and parts[1] == "SELECT":
        selected_id = parts[2]
        matched = context.get("matched_properties", [])

        selected = next(
            (
                item for item in matched
                if str(item.get("id")) == str(selected_id)
            ),
            None,
        )

        if not selected:
            return await deliver_text_dm(
                customer_id,
                "Sorry, this property selection is no longer available. Please request the options again.",
                planned_actions,
                tenant=tenant,
            )

        context["selected_property"] = selected
        context["quotation_requested"] = False
        context["gallery_index"] = 0

        await set_company_context(
            company_id, customer_id, context, STATE_COMPLETED
        )

        return await deliver_button_menu(
            customer_id,
            f"You selected {selected['name']}. Would you like to view demo photos, request a quotation, or see other options?",
            [
                {"title": "View demo photos", "payload": "SFPROP|GALLERY"},
                {"title": "Request quotation", "payload": "SFPROP|QUOTE"},
                {"title": "See other options", "payload": "SFPROP|MORE"},
            ],
            planned_actions,
            tenant=tenant,
        )

    if len(parts) == 2 and parts[1] == "GALLERY":
        if not context.get("selected_property"):
            return await deliver_text_dm(
                customer_id,
                "Please select a property before viewing its demo gallery.",
                planned_actions,
                tenant=tenant,
            )

        context["gallery_index"] = 0

        return await deliver_property_gallery(
            customer_id,
            context,
            planned_actions,
            start_index=0,
            tenant=tenant,
        )

    if len(parts) == 2 and parts[1] == "MORE_PHOTOS":
        return await deliver_property_gallery(
            customer_id,
            context,
            planned_actions,
            start_index=context.get("gallery_index", 0),
            tenant=tenant,
        )

    if len(parts) == 2 and parts[1] == "QUOTE":
        selected = context.get("selected_property")

        if not selected:
            return await deliver_text_dm(
                customer_id,
                "Please select a property first.",
                planned_actions,
                tenant=tenant,
            )

        status = await deliver_text_dm(
            customer_id,
            f"Thank you! Your quotation request for {selected['name']} has been recorded. "
            "This is a request only, not a confirmed quotation or booking.",
            planned_actions,
            tenant=tenant,
        )

        if status != "sent":
            return status

        context["quotation_requested"] = True
        context["site_visit_requested"] = False
        context["site_visit_declined"] = False

        await set_company_context(
            company_id, customer_id, context, STATE_COMPLETED
        )

        return await deliver_quick_reply_menu(
            customer_id,
            "Would you also like to arrange a site visit for this property?",
            [
                {"title": "Yes", "payload": "SFVISIT|YES"},
                {"title": "No", "payload": "SFVISIT|NO"},
            ],
            planned_actions,
            tenant=tenant,
        )

    if len(parts) == 2 and parts[1] == "MORE":
        service_id = context.get("service_id")
        filters = context.get("property_filters")

        if not filters or not await is_company_property_service(company_id, service_id):
            return await deliver_text_dm(
                customer_id,
                "Please complete your property requirements before requesting more options.",
                planned_actions,
                tenant=tenant,
            )

        properties = await run_in_threadpool(
            real_estate_service.find_properties_for_customer,
            company_id,
            filters,
        )

        next_index = context.get("property_page_next_start", 0)

        if not properties or next_index >= len(properties):
            return await deliver_text_dm(
                customer_id,
                "There are no more matching demo properties to display.",
                planned_actions,
                tenant=tenant,
            )

        return await deliver_property_page(
            customer_id,
            properties,
            context,
            planned_actions,
            start_index=next_index,
            tenant=tenant,
        )

    return "unknown_property_action"


# ============================================================
# SITE VISIT ACTIONS
# ============================================================

async def handle_site_visit_payload(
    customer_id,
    payload,
    planned_actions,
    company_id,
    tenant=None,
):
    if not tenant:
        return "instagram_tenant_context_missing"

    if int(company_id) != int(tenant["company_id"]):
        return "tenant_company_mismatch"

    company_id = int(tenant["company_id"])
    context = await get_company_context(company_id, customer_id)

    if (
        not context
        or not context.get("quotation_requested")
        or not context.get("selected_property")
    ):
        return await deliver_text_dm(
            customer_id,
            "Please select a property and request its quotation before arranging a site visit.",
            planned_actions,
            tenant=tenant,
        )

    parts = payload.split("|")
    action = parts[1].upper() if len(parts) > 1 else ""
    selected = context["selected_property"]

    if action == "YES":
        context["site_visit_requested"] = True
        context["site_visit_declined"] = False

        await set_company_context(
            company_id, customer_id, context, STATE_SITE_VISIT_DATE
        )

        return await deliver_text_dm(
            customer_id,
            f"Great! Let's arrange a visit to {selected.get('name', 'this property')}.\n"
            "Please enter your preferred visit date in DD-MM-YYYY format.\n"
            "Example: 28-12-2026",
            planned_actions,
            tenant=tenant,
        )

    if action == "NO":
        context["site_visit_requested"] = False
        context["site_visit_declined"] = True

        await set_company_context(
            company_id, customer_id, context, STATE_COMPLETED
        )

        return await deliver_text_dm(
            customer_id,
            "No problem! Your quotation request remains recorded. Thank you!",
            planned_actions,
            tenant=tenant,
        )

    if action == "MANUAL":
        context["site_visit_requested"] = True

        await set_company_context(
            company_id, customer_id, context, STATE_SITE_VISIT_DATETIME
        )

        return await deliver_text_dm(
            customer_id,
            "Please type your preferred date and time in DD-MM-YYYY HH:MM format. Example: 28-12-2026 10:00",
            planned_actions,
            tenant=tenant,
        )

    if action == "SLOT" and len(parts) == 3:
        try:
            preferred = datetime.fromisoformat(parts[2])

            if preferred.tzinfo is None:
                preferred = preferred.replace(
                    tzinfo=ZoneInfo("Asia/Kolkata")
                )

            if preferred.minute != 0:
                raise ValueError("Please select one of the displayed hourly slots.")

            property_id = int(selected["id"])
            local_slot = preferred.astimezone(ZoneInfo("Asia/Kolkata"))

            available = await run_in_threadpool(
                site_visit_service.get_available_slots,
                company_id,
                property_id,
                local_slot.date(),
            )

            slot_start = local_slot.replace(
                minute=0, second=0, microsecond=0
            )

            if not any(item["slot"] == slot_start for item in available):
                raise ValueError(
                    "That time slot is no longer available. Please choose another date."
                )

            booking = await run_in_threadpool(
                site_visit_service.create_booking,
                company_id,
                customer_id,
                property_id,
                preferred.astimezone(timezone.utc),
            )

            context["site_visit_booking_id"] = booking["id"]
            context["site_visit_booking_status"] = booking["booking_status"]
            context["site_visit_preferred_at"] = preferred.isoformat()

            await set_company_context(
                company_id, customer_id, context, STATE_COMPLETED
            )

            display_time = preferred.strftime("%d-%m-%Y %I:%M %p")

            if booking.get("duplicate"):
                message = (
                    f"Your site-visit request for {selected.get('name', 'this property')} "
                    f"on {display_time} is already recorded. Our team will contact you."
                )
            else:
                message = (
                    f"Thank you! Your site-visit request for {selected.get('name', 'this property')} "
                    f"on {display_time} has been recorded. Our team will contact you to confirm. "
                    "This is a request, not a confirmed appointment."
                )

            message = append_property_broker_details(message, booking)

            return await deliver_text_dm(
                customer_id, message, planned_actions, tenant=tenant
            )

        except (ValueError, TypeError) as error:
            message = str(error) or "That slot could not be selected."

            if (
                "fully booked" in message.casefold()
                or "no longer available" in message.casefold()
            ):
                await set_company_context(
                    company_id, customer_id, context, STATE_SITE_VISIT_DATE
                )
                message += " Please enter another date in DD-MM-YYYY format."

            return await deliver_text_dm(
                customer_id, message, planned_actions, tenant=tenant
            )

    return "unknown_site_visit_action"


# ============================================================
# POSTBACK / QUICK REPLY ROUTER
# ============================================================

async def handle_postback(
    company_id,
    customer_id,
    payload,
    planned_actions,
    tenant,
):
    if not payload:
        return "empty_payload"

    if payload == "SELECT_REAL_ESTATE":
        await set_company_state(
            company_id, customer_id, STATE_REAL_ESTATE
        )

        return await deliver_category_menus(
            customer_id,
            "🏡 Choose your real estate service:",
            REAL_ESTATE_CATEGORIES,
            planned_actions,
            tenant=tenant,
        )

    if payload in SERVICE_CODES:
        return await start_service_questions(
            company_id,
            customer_id,
            payload,
            planned_actions,
            tenant,
        )

    if payload.startswith("SFQ|"):
        return await handle_question_payload(
            company_id,
            customer_id,
            payload,
            planned_actions,
            tenant,
        )

    if payload.startswith("SFPROP|"):
        return await handle_property_payload(
            customer_id,
            payload,
            planned_actions,
            company_id,
            tenant=tenant,
        )

    if payload.startswith("SFVISIT|"):
        return await handle_site_visit_payload(
            customer_id,
            payload,
            planned_actions,
            company_id,
            tenant=tenant,
        )

    if payload == "SFNEXT|RESTART":
        await clear_company_state(company_id, customer_id)
        status = await deliver_welcome_menu(
            customer_id, planned_actions, tenant=tenant
        )
        if status == "sent":
            await set_company_state(company_id, customer_id, STATE_WELCOME)
        return status

    if payload == "SFNEXT|OPTIONS":
        context = await get_company_context(company_id, customer_id)
        filters = (context or {}).get("property_filters")

        if not filters:
            return await deliver_text_dm(
                customer_id,
                "Please complete your property requirements first.",
                planned_actions,
                tenant=tenant,
            )

        properties = await run_in_threadpool(
            real_estate_service.find_properties_for_customer,
            company_id,
            filters,
        )

        return await deliver_property_page(
            customer_id,
            properties,
            context,
            planned_actions,
            tenant=tenant,
        )

    if payload == "SFNEXT|QUOTE":
        context = await get_company_context(company_id, customer_id)

        if context and context.get("selected_property"):
            return await handle_property_payload(
                customer_id,
                "SFPROP|QUOTE",
                planned_actions,
                company_id,
                tenant=tenant,
            )

        return await deliver_text_dm(
            customer_id,
            "Please select a property first so I can record your quotation request.",
            planned_actions,
            tenant=tenant,
        )

    return "unknown_postback_payload"


# ============================================================
# INCOMING NORMAL TEXT MESSAGE HANDLER
# ============================================================

async def handle_incoming_text(
    company_id,
    customer_id,
    account_id,
    message_text,
    planned_actions,
    tenant,
):
    current_state = await get_company_state(company_id, customer_id)
    normalized = " ".join(str(message_text or "").lower().split())
    is_greeting = is_greeting_message(message_text)
    history = await get_history(company_id, customer_id)

    # A first greeting starts the permanent guided journey with its action
    # button. Substantive first messages bypass the menu and go straight to
    # the NLP/property interpreter below.
    if current_state in {None, STATE_WELCOME} and is_greeting:
        status = await deliver_welcome_menu(
            customer_id, planned_actions, tenant=tenant
        )
        if status == "sent":
            await set_company_state(
                company_id, customer_id, STATE_WELCOME
            )
        return WELCOME_MESSAGE, status, "initial_welcome_sent"

    # Allow customers to continue if Instagram did not render the button.
    typed_command = re.sub(r"[^\w\s]", "", normalized).strip()
    if current_state == STATE_WELCOME and typed_command in {
        "real estate", "realestate", "property", "properties", "explore properties"
    }:
        status = await handle_postback(
            company_id,
            customer_id,
            "SELECT_REAL_ESTATE",
            planned_actions,
            tenant,
        )
        return None, status, "typed_real_estate_selection"

    # Structured site-visit date selection.
    if current_state == STATE_SITE_VISIT_DATE:
        context = await get_company_context(company_id, customer_id) or {}
        selected = context.get("selected_property")

        if (
            not context
            or not context.get("quotation_requested")
            or not context.get("site_visit_requested")
            or not selected
        ):
            reply = (
                "Your site-visit request session could not be found. "
                "Please select a property and request a quotation again."
            )
            status = await deliver_text_dm(
                customer_id, reply, planned_actions, tenant=tenant
            )
            return reply, status, "missing_site_visit_context"

        try:
            visit_date = parse_site_visit_date(message_text)
            property_id = int(selected["id"])
            available_slots = await run_in_threadpool(
                site_visit_service.get_available_slots,
                company_id,
                property_id,
                visit_date,
            )

            if not available_slots:
                reply = (
                    "There are no available site-visit slots on that date. "
                    "Please enter another date in DD-MM-YYYY format."
                )
                status = await deliver_text_dm(
                    customer_id, reply, planned_actions, tenant=tenant
                )
                return reply, status, "site_visit_no_slots"

            context["site_visit_preferred_date"] = visit_date.isoformat()
            await set_company_context(
                company_id, customer_id, context, STATE_SITE_VISIT_SLOT
            )

            quick_replies = []
            for item in available_slots:
                slot = item.get("slot") if isinstance(item, dict) else None
                if not slot:
                    continue
                local_slot = slot.astimezone(ZoneInfo("Asia/Kolkata"))
                quick_replies.append({
                    "title": local_slot.strftime("%I:%M %p"),
                    "payload": f"SFVISIT|SLOT|{local_slot.isoformat()}",
                })

            quick_replies = quick_replies[:12]
            quick_replies.append({
                "title": "Enter date & time",
                "payload": "SFVISIT|MANUAL",
            })

            if len(quick_replies) == 1:
                reply = (
                    "I couldn't find selectable slots for that date. "
                    "Please enter another date in DD-MM-YYYY format."
                )
                status = await deliver_text_dm(
                    customer_id, reply, planned_actions, tenant=tenant
                )
                await set_company_context(
                    company_id, customer_id, context, STATE_SITE_VISIT_DATE
                )
                return reply, status, "site_visit_slots_unavailable"

            reply = (
                f"Available site-visit times for {visit_date.strftime('%d-%m-%Y')}:"
            )
            status = await deliver_quick_reply_menu(
                customer_id,
                reply,
                quick_replies,
                planned_actions,
                tenant=tenant,
            )
            return reply, status, "site_visit_slots_sent"

        except (ValueError, TypeError) as error:
            reply = str(error)
            status = await deliver_text_dm(
                customer_id, reply, planned_actions, tenant=tenant
            )
            return reply, status, "site_visit_date_validation_failed"

    if current_state == STATE_SITE_VISIT_SLOT:
        reply = (
            "Please tap one of the available times above, or choose "
            "'Enter date & time' to type your preferred slot."
        )
        status = await deliver_text_dm(
            customer_id, reply, planned_actions, tenant=tenant
        )
        return reply, status, "awaiting_site_visit_slot_selection"

    # Manual site-visit date/time entry.
    if current_state == STATE_SITE_VISIT_DATETIME:
        context = await get_company_context(company_id, customer_id)
        selected = context.get("selected_property") if context else None

        if (
            not context
            or not context.get("quotation_requested")
            or not context.get("site_visit_requested")
            or not selected
        ):
            reply = (
                "Your site-visit request session could not be found. "
                "Please request a quotation again."
            )
            status = await deliver_text_dm(
                customer_id, reply, planned_actions, tenant=tenant
            )
            return reply, status, "missing_site_visit_context"

        try:
            preferred = parse_site_visit_datetime(message_text)
            property_id = int(selected["id"])

            booking = await run_in_threadpool(
                site_visit_service.create_booking,
                company_id,
                customer_id,
                property_id,
                preferred.astimezone(timezone.utc),
            )

            context["site_visit_booking_id"] = booking["id"]
            context["site_visit_booking_status"] = booking["booking_status"]
            context["site_visit_preferred_at"] = preferred.isoformat()

            await set_company_context(
                company_id, customer_id, context, STATE_COMPLETED
            )

            display = preferred.strftime("%d-%m-%Y %I:%M %p")
            if booking.get("duplicate"):
                reply = (
                    f"Your site-visit request for {selected.get('name', 'this property')} "
                    f"on {display} is already recorded. Our team will contact you."
                )
                reply_status = "site_visit_request_already_recorded"
            else:
                reply = (
                    f"Thank you! Your site-visit request for {selected.get('name', 'this property')} "
                    f"on {display} has been recorded. Our team will contact you to confirm. "
                    "This is a request, not a confirmed appointment."
                )
                reply_status = "site_visit_request_recorded"

            reply = append_property_broker_details(reply, booking)
            status = await deliver_text_dm(
                customer_id, reply, planned_actions, tenant=tenant
            )
            return reply, status, reply_status

        except (ValueError, TypeError) as error:
            reply = str(error)
            status = await deliver_text_dm(
                customer_id, reply, planned_actions, tenant=tenant
            )
            return reply, status, "site_visit_booking_validation_failed"

    context = await get_company_context(company_id, customer_id) or {}

    # Continue the existing guided lead-requirements questionnaire when one
    # is active. This keeps its saved answers and question progression intact.
    if (
        current_state == STATE_REQUIREMENTS
        and context
        and context.get("service_id")
    ):
        try:
            status = await handle_requirement_text(
                company_id,
                customer_id,
                message_text,
                context,
                history,
                planned_actions,
                tenant,
            )
            return None, status, "guided_requirement_answer"
        except Exception as error:
            print("Guided requirement handling failed:", str(error))
            reply = (
                "Sorry, I couldn't save that answer. "
                "Could you please send it once more?"
            )
            status = await deliver_text_dm(
                customer_id, reply, planned_actions, tenant=tenant
            )
            return reply, status, "guided_requirement_answer_failed"

    # Classify every ordinary message with the property interpreter. It will
    # return handled=False for unrelated chat, allowing the conversational AI
    # to answer normally. No previous property filters are required.
    if not is_greeting:
        try:
            handled, status, reply, reply_status = (
                await process_natural_property_message(
                    customer_id,
                    message_text,
                    history,
                    planned_actions,
                    context=context,
                    company_id=company_id,
                    tenant=tenant,
                )
            )
            if handled:
                return reply, status, reply_status
        except Exception as error:
            print("Natural property enquiry processing failed:", str(error))

    try:
        reply = await run_in_threadpool(
            ai_reply_service.generate_reply,
            message_text,
            history,
            customer_id,
            company_id=company_id,
        )
        reply = make_one_line_reply(reply)
    except Exception as error:
        print("Instagram conversational AI reply failed:", str(error))
        reply = ""

    if not reply:
        reply = (
            "Sorry, I couldn't process that just now. "
            "Could you please message me again?"
        )

    status = await deliver_text_dm(
        customer_id, reply, planned_actions, tenant=tenant
    )
    return reply, status, "ai_conversational_reply"


# ============================================================
# WEBHOOK VERIFICATION
# ============================================================

@router.get("/instagram")
async def verify_instagram_webhook(
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
):
    valid_tokens = {
        settings.META_VERIFY_TOKEN,
        settings.KIRUBA_META_VERIFY_TOKEN,
    }

    if (
        hub_mode == "subscribe"
        and hub_verify_token in valid_tokens
        and hub_challenge
    ):
        return PlainTextResponse(content=hub_challenge)

    raise HTTPException(
        status_code=403,
        detail="Webhook verification failed",
    )
# ============================================================
# MAIN WEBHOOK RECEIVER
# ============================================================

@router.post("/instagram")
async def receive_webhook(request: Request):
    body = await request.body()
    signature = request.headers.get("X-Hub-Signature-256")

    if not verify_meta_signature(body, signature):
        raise HTTPException(
            status_code=403,
            detail="Invalid webhook signature",
        )

    try:
        data = json.loads(body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON payload",
        )

    planned_actions = []
    dm_results = []
    postback_results = []

    # --------------------------------------------------------
    # 1. COMMENT PROCESSING
    # --------------------------------------------------------

    try:
        processing_result = comment_processor.process_event(
            data,
            keyword="price",
        )
    except Exception as error:
        print("Comment processor failed:", str(error))
        processing_result = {"results": [], "error": str(error)}

    for result in processing_result.get("results", []):
        comment_id = result.get("comment_id")
        commenter_id = result.get("commenter_id")
        comment_text = result.get("comment_text", "")
        account_id = result.get("account_id")

        if not account_id or not comment_id:
            result["reply_status"] = "comment_or_account_id_missing"
            continue

        tenant = await get_instagram_tenant_context(account_id)

        if not tenant:
            result["reply_status"] = "company_connection_not_found"
            continue

        company_id = tenant["company_id"]

        if str(commenter_id) == str(account_id):
            result["reply_status"] = "own_comment_ignored"
            continue

        if not await claim_event(company_id, "comment", comment_id):
            result["reply_status"] = "duplicate_ignored"
            continue

        if not result.get("matched"):
            result["reply_status"] = "keyword_not_matched"
            await mark_event_processed(company_id, "comment", comment_id)
            continue

        try:
            history = (
                await get_history(company_id, commenter_id)
                if commenter_id else []
            )

            public_reply = await run_in_threadpool(
                ai_reply_service.generate_comment_reply,
                comment_text,
                company_id=company_id,
            )

            private_message = await run_in_threadpool(
                ai_reply_service.generate_reply,
                comment_text,
                history,
                commenter_id,
                company_id=company_id,
            )

            if commenter_id:
                await add_history_message(
                    company_id,
                    commenter_id,
                    "user",
                    comment_text,
                    account_id,
                )
                await add_history_message(
                    company_id,
                    commenter_id,
                    "assistant",
                    private_message,
                    account_id,
                )

            result["public_ai_reply"] = public_reply
            result["private_ai_reply"] = private_message

            if settings.PUBLIC_COMMENT_REPLY_ENABLED:
                try:
                    response = await instagram_service.send_public_comment_reply(
                        comment_id=comment_id,
                        message=public_reply,
                        access_token=tenant["access_token"],
                    )
                    result["public_reply_status"] = "sent"
                    result["public_reply_response"] = response
                except Exception as error:
                    result["public_reply_status"] = "failed"
                    result["public_reply_error"] = str(error)
            else:
                result["public_reply_status"] = "generated_test_mode_not_sent"

            if settings.PRIVATE_REPLY_ENABLED:
                try:
                    response = await private_reply_service.send_private_reply(
                        comment_id=comment_id,
                        message=private_message,
                        access_token=tenant["access_token"],
                        instagram_account_id=str(account_id),
                    )
                    result["private_reply_status"] = "sent"
                    result["private_reply_response"] = response
                except Exception as error:
                    result["private_reply_status"] = "failed"
                    result["private_reply_error"] = str(error)
            else:
                result["private_reply_status"] = "generated_test_mode_not_sent"

            result["reply_status"] = "ai_responses_generated"
            await mark_event_processed(company_id, "comment", comment_id)

        except Exception as error:
            await mark_event_failed(company_id, "comment", comment_id, error)
            result["reply_status"] = "generation_failed"
            result["error"] = str(error)

    # --------------------------------------------------------
    # 2. BUTTON POSTBACKS AND QUICK REPLIES
    # --------------------------------------------------------

    incoming_postbacks = extract_postbacks(data)

    for event in incoming_postbacks:
        customer_id = event.get("sender_id")
        account_id = event.get("account_id")
        payload = event.get("payload")
        event_type = event.get("event_type") or "postback"

        if not customer_id or not account_id:
            postback_results.append({
                **event,
                "reply_status": "sender_or_account_missing",
            })
            continue

        tenant = await get_instagram_tenant_context(account_id)

        if not tenant:
            postback_results.append({
                **event,
                "reply_status": "instagram_company_connection_not_found",
            })
            continue

        company_id = tenant["company_id"]

        if str(customer_id) == str(account_id):
            postback_results.append({
                **event,
                "reply_status": "own_postback_ignored",
            })
            continue

        event_id = (
            event.get("message_id")
            or f"{event_type}:{customer_id}:{event.get('timestamp')}:{payload}"
        )

        if not await claim_event(company_id, event_type, event_id):
            postback_results.append({
                **event,
                "reply_status": "duplicate_ignored",
            })
            continue

        try:
            status = await handle_postback(
                company_id,
                customer_id,
                payload,
                planned_actions,
                tenant,
            )

            if status == "sent":
                await mark_event_processed(
                    company_id, event_type, event_id
                )
                postback_status = "processed"
            else:
                await mark_event_failed(
                    company_id,
                    event_type,
                    event_id,
                    f"Instagram postback delivery was not successful: {status}",
                )
                postback_status = "delivery_failed_retryable"

            postback_results.append({
                **event,
                "reply_status": postback_status,
                "delivery_status": status,
            })

        except Exception as error:
            await mark_event_failed(company_id, event_type, event_id, error)
            print("Instagram postback processing failed:", str(error))
            postback_results.append({
                **event,
                "reply_status": "processing_failed",
                "error": str(error),
            })

       # --------------------------------------------------------
    # 3. NORMAL INCOMING TEXT DMS
    # --------------------------------------------------------

    try:
        dm_messages = dm_processor.extract_messages(data)
    except Exception as error:
        print("DM extraction failed:", str(error))
        dm_messages = []

    for message in dm_messages:
        message_id = message.get("message_id")
        customer_id = message.get("sender_id")
        message_text = message.get("message_text") or ""
        account_id = message.get("account_id")

        if not customer_id or not account_id or not message_id:
            dm_results.append({
                **message,
                "reply_status": "message_or_account_id_missing",
            })
            continue

        if str(customer_id) == str(account_id):
            dm_results.append({
                **message,
                "reply_status": "own_message_ignored",
            })
            continue

        tenant = await get_instagram_tenant_context(account_id)

        if not tenant:
            dm_results.append({
                **message,
                "reply_status": "instagram_company_connection_not_found",
            })
            continue

        company_id = tenant["company_id"]

        if not await claim_event(company_id, "message", message_id):
            dm_results.append({
                **message,
                "reply_status": "duplicate_ignored",
            })
            continue

        # ----------------------------------------------------
        # PROCESS THE INBOUND DM
        # Keep the whole claimed-event lifecycle inside this try block.
        # If profile lookup, storage, bot/AI processing, or delivery raises,
        # the event is marked failed so Meta retries can reclaim it.
        # ----------------------------------------------------
        customer_name = None
        customer_username = None

        try:
            customer_profile = await get_instagram_customer_profile(
                customer_id,
                tenant,
            )
            customer_name = customer_profile.get("customer_name")
            customer_username = customer_profile.get("customer_username")

            try:
                await run_in_threadpool(
                    save_instagram_message,
                    company_id,
                    str(account_id),
                    str(customer_id),
                    "user",
                    message_text,
                    customer_name,
                    customer_username,
                )
            except Exception as storage_error:
                # Message persistence must not prevent the bot/AI reply.
                print(
                    "Instagram inbound message storage failed:",
                    str(storage_error),
                )

            reply, delivery_status, reply_status = await handle_incoming_text(
                company_id,
                customer_id,
                account_id,
                message_text,
                planned_actions,
                tenant,
            )

            # Store the customer message in company/account-scoped history.
            await add_history_message(
                company_id,
                customer_id,
                "user",
                message_text,
                account_id,
            )

            if reply and delivery_status == "sent":
                await add_history_message(
                    company_id,
                    customer_id,
                    "assistant",
                    reply,
                    account_id,
                )

                try:
                    await run_in_threadpool(
                        save_instagram_message,
                        company_id,
                        str(account_id),
                        str(customer_id),
                        "assistant",
                        reply,
                        customer_name,
                        customer_username,
                    )
                except Exception as storage_error:
                    print(
                        "Instagram assistant message storage failed:",
                        str(storage_error),
                    )

            # A webhook is complete only when the reply was delivered.
            # Failed sends stay retryable instead of becoming permanent duplicates.
            if delivery_status == "sent":
                await mark_event_processed(
                    company_id,
                    "message",
                    message_id,
                )
                final_reply_status = reply_status or "processed"
            else:
                await mark_event_failed(
                    company_id,
                    "message",
                    message_id,
                    f"Instagram DM delivery was not successful: {delivery_status}",
                )
                final_reply_status = "delivery_failed_retryable"

            history_after = await get_history(company_id, customer_id)

            dm_results.append({
                **message,
                "customer_name": customer_name,
                "customer_username": customer_username,
                "reply_status": final_reply_status,
                "original_reply_status": reply_status,
                "conversation_history_messages": len(history_after or []),
                "ai_reply": reply,
                "delivery_status": delivery_status,
            })

        except Exception as error:
            await mark_event_failed(company_id, "message", message_id, error)
            print("Instagram DM processing failed:", str(error))

            dm_results.append({
                **message,
                "customer_name": customer_name,
                "customer_username": customer_username,
                "reply_status": "processing_failed_retryable",
                "error": str(error),
            })

    # --------------------------------------------------------
    # 4. WEBHOOK RESPONSE
    # --------------------------------------------------------

    return {
        "status": "received",
        "message": "Instagram webhook event processed",
        "object": data.get("object"),
        "processing": processing_result,
        "dm_processing": {
            "total_messages": len(dm_messages),
            "results": dm_results,
        },
        "postback_processing": {
            "total_postbacks": len(incoming_postbacks),
            "results": postback_results,
        },
        "planned_actions": planned_actions,
        "dm_auto_reply_enabled": DM_AUTO_REPLY_ENABLED,
    }