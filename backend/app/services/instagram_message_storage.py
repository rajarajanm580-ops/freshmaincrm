from sqlmodel import Session, select

from app.database.connection import engine
from app.models.conversation import ConversationMessage


def save_instagram_message(
    company_id: int,
    instagram_account_id: str,
    customer_id: str,
    role: str,
    content: str,
    customer_name: str | None = None,
    customer_username: str | None = None,
):
    if engine is None:
        raise RuntimeError("Database is not configured.")

    if not company_id or company_id <= 0:
        raise ValueError("A valid company ID is required.")

    if not all([
        instagram_account_id,
        customer_id,
        role,
        content,
    ]):
        raise ValueError("Instagram message fields cannot be empty.")

    with Session(engine) as session:
        message = ConversationMessage(
            company_id=company_id,
            tenant_id=str(company_id),
            instagram_account_id=str(instagram_account_id),
            customer_id=str(customer_id),
            customer_name=customer_name,
            customer_username=customer_username,
            role=role,
            content=content,
        )

        session.add(message)
        session.commit()
        session.refresh(message)

        return message.id


def save_instagram_exchange(
    company_id: int,
    instagram_account_id: str,
    customer_id: str,
    customer_message: str,
    assistant_message: str,
    customer_name: str | None = None,
    customer_username: str | None = None,
):
    if engine is None:
        raise RuntimeError("Database is not configured.")

    if not isinstance(company_id, int) or company_id <= 0:
        raise ValueError("A valid company ID is required.")

    if not all([
        instagram_account_id,
        customer_id,
        customer_message,
        assistant_message,
    ]):
        raise ValueError("Instagram exchange fields cannot be empty.")

    with Session(engine) as session:
        session.add_all([
            ConversationMessage(
                company_id=company_id,
                tenant_id=str(company_id),
                instagram_account_id=str(instagram_account_id),
                customer_id=str(customer_id),
                customer_name=customer_name,
                customer_username=customer_username,
                role="user",
                content=customer_message,
            ),
            ConversationMessage(
                company_id=company_id,
                tenant_id=str(company_id),
                instagram_account_id=str(instagram_account_id),
                customer_id=str(customer_id),
                customer_name=customer_name,
                customer_username=customer_username,
                role="assistant",
                content=assistant_message,
            ),
        ])

        session.commit()