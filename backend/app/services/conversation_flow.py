
from typing import Any

from sqlmodel import Session

from app.database.connection import engine
from app.models.conversation_state import (
    ConversationState,
    utc_now,
)


class ConversationFlow:

    def _get_engine(self):
        if engine is None:
            raise RuntimeError("DATABASE_URL is not configured.")
        return engine

    def _get_conversation(
        self,
        session: Session,
        company_id: int,
        customer_id: str,
    ) -> ConversationState | None:

        if not isinstance(company_id, int) or company_id <= 0:
            raise ValueError("A valid company ID is required.")

        if not customer_id or not str(customer_id).strip():
            raise ValueError("Customer ID is required.")

        return session.get(
            ConversationState,
            (company_id, str(customer_id).strip()),
        )

    # GET CURRENT CONVERSATION STATE

    def get_state(
        self,
        company_id: int,
        customer_id: str,
    ) -> str | None:

        with Session(self._get_engine()) as session:
            conversation = self._get_conversation(
                session, company_id, customer_id
            )

            return conversation.state if conversation else None

    # SET CONVERSATION STATE

    def set_state(
        self,
        company_id: int,
        customer_id: str,
        state: str,
    ) -> None:

        with Session(self._get_engine()) as session:
            conversation = self._get_conversation(
                session, company_id, customer_id
            )

            if conversation is None:
                conversation = ConversationState(
                    company_id=company_id,
                    customer_id=str(customer_id).strip(),
                    state=state,
                    context={},
                )
            else:
                conversation.state = state
                conversation.updated_at = utc_now()

            session.add(conversation)
            session.commit()

    # GET SAVED CONVERSATION CONTEXT

    def get_context(
        self,
        company_id: int,
        customer_id: str,
    ) -> dict:

        with Session(self._get_engine()) as session:
            conversation = self._get_conversation(
                session, company_id, customer_id
            )

            if conversation is None:
                return {}

            return dict(conversation.context or {})

    # REPLACE COMPLETE CONVERSATION CONTEXT

    def set_context(
        self,
        company_id: int,
        customer_id: str,
        context: dict[str, Any],
        state: str | None = None,
    ) -> None:

        with Session(self._get_engine()) as session:
            conversation = self._get_conversation(
                session, company_id, customer_id
            )

            if conversation is None:
                conversation = ConversationState(
                    company_id=company_id,
                    customer_id=str(customer_id).strip(),
                    state=state or "collecting_requirements",
                    context=context,
                )
            else:
                conversation.context = context

                if state is not None:
                    conversation.state = state

                conversation.updated_at = utc_now()

            session.add(conversation)
            session.commit()

    # UPDATE CONTEXT WITHOUT LOSING EXISTING ANSWERS

    def update_context(
        self,
        company_id: int,
        customer_id: str,
        updates: dict[str, Any],
        state: str | None = None,
    ) -> dict:

        with Session(self._get_engine()) as session:
            conversation = self._get_conversation(
                session, company_id, customer_id
            )

            if conversation is None:
                conversation = ConversationState(
                    company_id=company_id,
                    customer_id=str(customer_id).strip(),
                    state=state or "collecting_requirements",
                    context={},
                )

            current_context = dict(conversation.context or {})
            current_context.update(updates)

            conversation.context = current_context

            if state is not None:
                conversation.state = state

            conversation.updated_at = utc_now()

            session.add(conversation)
            session.commit()

            return current_context

    # CLEAR CONVERSATION

    def clear_state(
        self,
        company_id: int,
        customer_id: str,
    ) -> None:

        with Session(self._get_engine()) as session:
            conversation = self._get_conversation(
                session, company_id, customer_id
            )

            if conversation is not None:
                session.delete(conversation)
                session.commit()


conversation_flow = ConversationFlow()
