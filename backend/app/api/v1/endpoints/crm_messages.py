
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, select

import httpx

from app.core.auth_dependencies import get_current_user
from app.core.config import settings
from app.database.connection import engine
from app.models.user import User
from app.models.conversation import ConversationMessage
from app.services.instagram_connection_service import (
    instagram_connection_service,
)


router = APIRouter()


class ReplyRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


def get_company_id(current_user: User) -> int:
    if not current_user.company_id:
        raise HTTPException(
            status_code=403,
            detail="User is not associated with a company.",
        )

    return current_user.company_id


def parse_conversation_id(conversation_id: str):
    parts = conversation_id.split(":", 1)

    if len(parts) != 2 or not all(parts):
        raise HTTPException(
            status_code=400,
            detail="Invalid conversation ID.",
        )

    return parts[0], parts[1]


def get_owned_connection(company_id: int, account_id: str):
    connection = instagram_connection_service.get_connection_by_account(
        company_id,
        account_id,
    )

    if not connection or not connection.is_active:
        raise HTTPException(
            status_code=404,
            detail="Instagram account is not connected to this CRM company.",
        )

    return connection


def has_repeated_chunks(token: str) -> bool:
    """Detect whether a token consists of identical repeated chunks."""
    length = len(token)

    for count in range(2, 6):
        if length % count != 0:
            continue

        chunk_length = length // count
        chunk = token[:chunk_length]

        if chunk * count == token:
            return True

    return False



@router.get("/")
def list_conversations(
    current_user: User = Depends(get_current_user),
):
    company_id = get_company_id(current_user)

    if engine is None:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable.",
        )

    with Session(engine) as session:
        rows = session.exec(
            select(ConversationMessage)
            .where(ConversationMessage.company_id == company_id)
            .order_by(
                ConversationMessage.created_at.desc(),
                ConversationMessage.id.desc(),
            )
            .limit(1000)
        ).all()

    grouped = {}

    for row in rows:
        account_id = row.instagram_account_id

        if not account_id:
            continue

        key = f"{account_id}:{row.customer_id}"

        if key not in grouped:
            grouped[key] = {
                "customer_id": key,
                "customer_name": None,
                "customer_username": None,
                "last_message": row.content,
                "updated_at": row.created_at.isoformat(),
                "unread_count": 0,
            }

        conversation = grouped[key]

        # Recover customer details from any saved message.
        if row.customer_username and not conversation["customer_username"]:
            conversation["customer_username"] = row.customer_username

        if row.customer_name and not conversation["customer_name"]:
            conversation["customer_name"] = row.customer_name

    # Use username when display name is unavailable.
    for conversation in grouped.values():
        conversation["customer_name"] = (
            conversation["customer_name"]
            or conversation["customer_username"]
            or "Instagram Customer"
        )

    return {
        "conversations": list(grouped.values())
    }



@router.get("/{conversation_id}")
def get_conversation_messages(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
):
    company_id = get_company_id(current_user)
    account_id, customer_id = parse_conversation_id(conversation_id)

    get_owned_connection(company_id, account_id)

    if engine is None:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable.",
        )

    with Session(engine) as session:
        rows = session.exec(
            select(ConversationMessage)
            .where(
                ConversationMessage.company_id == company_id,
                ConversationMessage.instagram_account_id == account_id,
                ConversationMessage.customer_id == customer_id,
            )
            .order_by(
                ConversationMessage.created_at.asc(),
                ConversationMessage.id.asc(),
            )
        ).all()

    return {
        "messages": [
            {
                "id": row.id,
                "role": row.role,
                "content": row.content,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        ]
    }


@router.post("/{conversation_id}")
async def send_conversation_reply(
    conversation_id: str,
    payload: ReplyRequest,
    current_user: User = Depends(get_current_user),
):
    company_id = get_company_id(current_user)
    account_id, customer_id = parse_conversation_id(conversation_id)

    get_owned_connection(company_id, account_id)

    if engine is None:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable.",
        )

    access_token = instagram_connection_service.get_access_token(
        company_id,
        account_id,
    )

    if not access_token:
        raise HTTPException(
            status_code=400,
            detail="Instagram access token is unavailable. Reconnect the account.",
        )

    # Normalize surrounding whitespace without logging the token.
    access_token = access_token.strip()

    # Safe token diagnostics. Never print the token itself.
    print("\n========== INSTAGRAM TOKEN CHECK ==========")
    print("Company ID:", company_id)
    print("Instagram Account ID:", account_id)
    print("Token length:", len(access_token))
    print("Token has surrounding whitespace:", False)
    print("Token appears repeatedly concatenated:", has_repeated_chunks(access_token))
    print("===========================================\n")

    if has_repeated_chunks(access_token):
        raise HTTPException(
            status_code=500,
            detail="Stored Instagram token appears duplicated. Token was not sent to Meta.",
        )

    message_text = payload.message.strip()

    if not message_text:
        raise HTTPException(
            status_code=400,
            detail="Reply cannot be empty.",
        )

    api_url = (
        f"https://graph.facebook.com/"
        f"{settings.META_GRAPH_API_VERSION}/{account_id}/messages"
    )

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                api_url,
                json={
                    "recipient": {"id": customer_id},
                    "message": {"text": message_text},
                },
                params={"access_token": access_token},
            )

        if not response.is_success:
            try:
                error_data = response.json().get("error", {})
            except (ValueError, AttributeError):
                error_data = {}

            # Never log Meta's message or raw response.
            print("\n========== INSTAGRAM SEND ERROR ==========")
            print("HTTP STATUS:", response.status_code)
            print("ERROR TYPE:", error_data.get("type"))
            print("ERROR CODE:", error_data.get("code"))
            print("ERROR SUBCODE:", error_data.get("error_subcode"))
            print("FB TRACE ID:", error_data.get("fbtrace_id"))
            print("==========================================\n")

            raise HTTPException(
                status_code=502,
                detail={
                    "message": "Meta rejected the Instagram message request.",
                    "type": error_data.get("type"),
                    "code": error_data.get("code"),
                    "error_subcode": error_data.get("error_subcode"),
                    "fbtrace_id": error_data.get("fbtrace_id"),
                },
            )

    except httpx.RequestError as error:
        # Do not print exception text; it may contain request details.
        print(
            "INSTAGRAM CONNECTION ERROR:",
            type(error).__name__,
        )
        raise HTTPException(
            status_code=502,
            detail="Could not connect to Instagram API.",
        )

    try:
        with Session(engine) as session:
            outgoing_message = ConversationMessage(
                company_id=company_id,
                tenant_id=str(company_id),
                instagram_account_id=account_id,
                customer_id=customer_id,
                role="assistant",
                content=message_text,
            )

            session.add(outgoing_message)
            session.commit()
            session.refresh(outgoing_message)

    except Exception:
        print("INSTAGRAM MESSAGE DATABASE SAVE ERROR")
        raise HTTPException(
            status_code=500,
            detail=(
                "Instagram sent the reply, but the CRM could not save it. "
                "Please refresh the conversation."
            ),
        )

    return {
        "success": True,
        "message": "Instagram reply sent and saved.",
    }
