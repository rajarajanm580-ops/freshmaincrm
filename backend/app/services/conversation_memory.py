
from sqlmodel import Session, select

from app.database.connection import engine
from app.models.conversation import ConversationMessage


class ConversationMemory:

    MAX_MESSAGES = 10

    def _get_engine(self):
        if engine is None:
            raise RuntimeError(
                "DATABASE_URL is not configured."
            )
        return engine

    def _validate_ids(
        self,
        company_id: int,
        customer_id: str,
    ):
        if not isinstance(company_id, int) or company_id <= 0:
            raise ValueError("A valid company ID is required.")

        if not customer_id or not str(customer_id).strip():
            raise ValueError("Customer ID is required.")

    # GET CONVERSATION HISTORY

    def get_history(
        self,
        company_id: int,
        customer_id: str,
    ) -> list[dict[str, str]]:

        self._validate_ids(company_id, customer_id)

        with Session(self._get_engine()) as session:

            statement = (
                select(ConversationMessage)
                .where(
                    ConversationMessage.company_id == company_id,
                    ConversationMessage.customer_id == str(customer_id).strip(),
                )
                .order_by(
                    ConversationMessage.created_at.desc(),
                    ConversationMessage.id.desc(),
                )
                .limit(self.MAX_MESSAGES)
            )

            messages = session.exec(statement).all()
            messages.reverse()

            return [
                {
                    "role": message.role,
                    "content": message.content,
                }
                for message in messages
            ]

    # ADD CONVERSATION MESSAGE

    def add_message(
        self,
        company_id: int,
        customer_id: str,
        role: str,
        content: str,
        instagram_account_id: str | None = None,
    ) -> None:

        self._validate_ids(company_id, customer_id)

        if role not in ("user", "assistant"):
            raise ValueError("Invalid conversation role.")

        if not content or not content.strip():
            raise ValueError("Message content is required.")

        with Session(self._get_engine()) as session:

            message = ConversationMessage(
                company_id=company_id,
                customer_id=str(customer_id).strip(),
                tenant_id=str(company_id),
                instagram_account_id=instagram_account_id,
                role=role,
                content=content.strip(),
            )

            session.add(message)
            session.commit()

            # Retain the latest 10 messages for this company/customer.
            statement = (
                select(ConversationMessage)
                .where(
                    ConversationMessage.company_id == company_id,
                    ConversationMessage.customer_id == str(customer_id).strip(),
                )
                .order_by(
                    ConversationMessage.created_at.desc(),
                    ConversationMessage.id.desc(),
                )
                .offset(self.MAX_MESSAGES)
            )

            older_messages = session.exec(statement).all()

            for old_message in older_messages:
                session.delete(old_message)

            if older_messages:
                session.commit()

    # CLEAR CONVERSATION HISTORY

    def clear_history(
        self,
        company_id: int,
        customer_id: str,
    ) -> None:

        self._validate_ids(company_id, customer_id)

        with Session(self._get_engine()) as session:

            statement = select(ConversationMessage).where(
                ConversationMessage.company_id == company_id,
                ConversationMessage.customer_id == str(customer_id).strip(),
            )

            messages = session.exec(statement).all()

            for message in messages:
                session.delete(message)

            session.commit()


conversation_memory = ConversationMemory()
