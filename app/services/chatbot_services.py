# app/services/chatbot_services.py
import re
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlmodel import Session, select

from app.schemas.chatbot import Chatbot
from app.schemas.chatbot_conversations import ChatbotConversation
from app.schemas.chatbot_messages import ChatbotMessage

# ============================================================
# Utility Functions
# ============================================================

def _generate_api_key() -> str:
    """Generate secure API key."""
    return secrets.token_urlsafe(32)

# ============================================================
# Chatbot CRUD
# ============================================================

def create_chatbot(
    session: Session,
    *,
    user_id: uuid.UUID,
    name: str,
    slug: Optional[str] = None,
    **extra_fields: Any,
) -> Chatbot:
    """Create a new chatbot."""

    chatbot = Chatbot(
        user_id=user_id,
        name=name,
        api_key=_generate_api_key(),
        **extra_fields,
    )

    session.add(chatbot)
    session.commit()
    session.refresh(chatbot)

    return chatbot


def get_chatbot_by_id(
    session: Session,
    chatbot_id: uuid.UUID,
) -> Optional[Chatbot]:
    """Fetch chatbot by ID."""
    return session.get(Chatbot, chatbot_id)


def list_chatbots(
    session: Session,
    *,
    user_id: Optional[uuid.UUID] = None,
) -> list[Chatbot]:
    """List active chatbots."""
    statement = select(Chatbot).where(Chatbot.deleted_at.is_(None))

    if user_id:
        statement = statement.where(Chatbot.user_id == user_id)

    return list(session.exec(statement).all())


def update_chatbot(
    session: Session,
    chatbot: Chatbot,
    updates: Dict[str, Any],
) -> Chatbot:
    """Update chatbot fields."""

    for key, value in updates.items():
        if value is None:
            continue

        setattr(chatbot, key, value)

    chatbot.updated_at = datetime.now(timezone.utc)
    chatbot.config_version = (chatbot.config_version or 1) + 1

    session.add(chatbot)
    session.commit()
    session.refresh(chatbot)

    return chatbot


def archive_chatbot(
    session: Session,
    chatbot: Chatbot,
) -> Chatbot:
    """Soft delete chatbot."""

    chatbot.status = "archived"
    chatbot.deleted_at = datetime.now(timezone.utc)
    chatbot.updated_at = datetime.now(timezone.utc)

    session.add(chatbot)
    session.commit()
    session.refresh(chatbot)

    return chatbot


# ============================================================
# Conversations
# ============================================================

def get_or_create_conversation(
    session: Session,
    *,
    chatbot_id: uuid.UUID,
    session_id: str,
    user_identifier: Optional[str] = None,
) -> ChatbotConversation:
    """Find or create a conversation."""

    statement = select(ChatbotConversation).where(
        ChatbotConversation.chatbot_id == chatbot_id,
        ChatbotConversation.session_id == session_id,
    )

    conversation = session.exec(statement).first()

    if conversation:
        if user_identifier and not conversation.user_identifier:
            conversation.user_identifier = user_identifier
            session.add(conversation)
            session.commit()
            session.refresh(conversation)
        return conversation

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
# Messages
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
    """Add a message to conversation."""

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
) -> list[ChatbotMessage]:
    """Fetch messages in chronological order."""

    statement = (
        select(ChatbotMessage)
        .where(ChatbotMessage.conversation_id == conversation_id)
        .order_by(ChatbotMessage.created_at.asc())
        .offset(offset)
        .limit(limit)
    )

    return list(session.exec(statement).all())