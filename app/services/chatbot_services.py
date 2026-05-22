# app/services/chatbot_services.py

import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlmodel import Session, select

from app.schemas.chatbot import Chatbot
from app.schemas.chatbot_conversations import ChatbotConversation
from app.schemas.chatbot_messages import ChatbotMessage

from app.types.chatbot_types import ChatbotMessageResponse

# ============================================================
# Utility Helpers
# ============================================================

def _generate_api_key() -> str:
    """
    Generate a secure API key for chatbot authentication.
    """
    return secrets.token_urlsafe(32)


def _utc_now() -> datetime:
    """
    Return current UTC time.
    """
    return datetime.now(timezone.utc)


# ============================================================
# Chatbot CRUD Operations
# ============================================================

def create_chatbot(
    session: Session,
    *,
    user_id: uuid.UUID,
    name: str,
    model_name: Optional[str] = None,
    model_provider: Optional[str] = None,
) -> Chatbot:
    """
    Create a new chatbot for a user.
    """

    chatbot = Chatbot(
        user_id=user_id,
        name=name,
        api_key=_generate_api_key(),
        model_name=model_name,
        model_provider=model_provider,
    )

    session.add(chatbot)
    session.commit()
    session.refresh(chatbot)

    return chatbot


def get_chatbot_by_id(
    session: Session,
    chatbot_id: uuid.UUID,
) -> Optional[Chatbot]:
    """
    Fetch a chatbot by its ID.
    """
    return session.get(Chatbot, chatbot_id)


def list_chatbots(
    session: Session,
    *,
    user_id: Optional[uuid.UUID] = None,
) -> list[Chatbot]:
    """
    List all active (non-deleted) chatbots.
    Optionally filter by user_id.
    """

    statement = select(Chatbot).where(Chatbot.deleted_at.is_(None))

    if user_id:
        statement = statement.where(Chatbot.user_id == user_id)

    return list(session.exec(statement))


def update_chatbot(
    session: Session,
    chatbot: Chatbot,
    updates: Dict[str, Any],
) -> Chatbot:
    """
    Update chatbot fields dynamically.
    Only non-null values will be applied.
    """

    for field, value in updates.items():
        if value is not None and hasattr(chatbot, field):
            setattr(chatbot, field, value)

    chatbot.updated_at = _utc_now()
    chatbot.config_version = (chatbot.config_version or 1) + 1

    session.add(chatbot)
    session.commit()
    session.refresh(chatbot)

    return chatbot


def archive_chatbot(
    session: Session,
    chatbot: Chatbot,
) -> Chatbot:
    """
    Soft delete (archive) a chatbot.
    """

    chatbot.status = "archived"
    chatbot.deleted_at = _utc_now()
    chatbot.updated_at = _utc_now()

    session.add(chatbot)
    session.commit()
    session.refresh(chatbot)

    return chatbot


# ============================================================
# Conversation Management
# ============================================================

def get_or_create_conversation(
    session: Session,
    *,
    chatbot_id: uuid.UUID,
    session_id: str,
    user_identifier: Optional[str] = None,
) -> ChatbotConversation:
    """
    Retrieve an existing conversation or create a new one.
    """

    statement = select(ChatbotConversation).where(
        ChatbotConversation.chatbot_id == chatbot_id,
        ChatbotConversation.session_id == session_id,
    )

    conversation = session.exec(statement).first()

    if conversation:
        # Update user_identifier if provided and missing
        if user_identifier and not conversation.user_identifier:
            conversation.user_identifier = user_identifier
            session.add(conversation)
            session.commit()
            session.refresh(conversation)

        return conversation

    # Create new conversation
    conversation = ChatbotConversation(
        chatbot_id=chatbot_id,
        session_id=session_id,
        user_identifier=user_identifier,
    )

    session.add(conversation)
    session.commit()
    session.refresh(conversation)

    return conversation


# ============================================================
# Message Management
# ============================================================

def add_message(
    session: Session,
    *,
    conversation_id: uuid.UUID,
    role: str,
    content: str,
    token_count: Optional[int] = None,
    response_time_ms: Optional[int] = None,
) -> ChatbotMessage:
    """
    Add a message to a conversation.
    """

    message = ChatbotMessage(
        conversation_id=conversation_id,
        role=role,
        content=content,
        token_count=token_count,
        response_time_ms=response_time_ms,
    )

    session.add(message)
    session.commit()
    session.refresh(message)

    return message


def list_messages(
    session: Session,
    *,
    conversation_id: uuid.UUID,
    limit: int = 200,
    offset: int = 0,
) -> list[ChatbotMessageResponse]:
    """
    Fetch conversation messages in chronological order.
    """

    statement = (
        select(ChatbotMessage)
        .where(ChatbotMessage.conversation_id == conversation_id)
        .order_by(ChatbotMessage.created_at.asc())
        .offset(offset)
        .limit(limit)
    )

    return list(session.exec(statement))