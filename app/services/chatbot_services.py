from __future__ import annotations

import re
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple, Type, TypeVar

from sqlmodel import Session, select

from app.schemas.chatbot import Chatbot
from app.schemas.chatbot_analytics_settings import ChatbotAnalyticsSettings
from app.schemas.chatbot_behavior_settings import ChatbotBehaviorSettings
from app.schemas.chatbot_conversations import ChatbotConversation
from app.schemas.chatbot_limits import ChatbotLimits
from app.schemas.chatbot_messages import ChatbotMessage
from app.schemas.chatbot_ui_settings import ChatbotUISettings
from app.schemas.chatbot_window_settings import ChatbotWindowSettings

_SETTINGS_T = TypeVar(
    "_SETTINGS_T",
    ChatbotUISettings,
    ChatbotBehaviorSettings,
    ChatbotWindowSettings,
    ChatbotLimits,
    ChatbotAnalyticsSettings,
)


def _slugify(value: str) -> str:
    value = (value or "").strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    value = value.strip("-")
    return value or "chatbot"


def _unique_slug(session: Session, base_slug: str) -> str:
    base_slug = _slugify(base_slug)
    slug = base_slug
    i = 2
    while session.exec(select(Chatbot).where(Chatbot.slug == slug)).first():
        slug = f"{base_slug}-{i}"
        i += 1
    return slug


def _generate_api_key() -> str:
    return secrets.token_urlsafe(32)


def chatbot_channel_name(chatbot_id: uuid.UUID, conversation_id: uuid.UUID) -> str:
    # Use private channels so the frontend can’t subscribe without auth.
    return f"private-chatbot-{chatbot_id.hex}-{conversation_id.hex}"


def create_chatbot(session: Session, *, user_id: uuid.UUID, name: str, slug: Optional[str] = None, **kwargs: Any) -> Chatbot:
    api_key = _generate_api_key()
    unique = _unique_slug(session, slug or name)
    chatbot = Chatbot(
        user_id=user_id,
        name=name,
        slug=unique,
        api_key=api_key,
        **kwargs,
    )
    session.add(chatbot)
    session.commit()
    session.refresh(chatbot)
    return chatbot


def get_chatbot_by_id(session: Session, chatbot_id: uuid.UUID) -> Optional[Chatbot]:
    return session.exec(select(Chatbot).where(Chatbot.id == chatbot_id)).first()


def get_chatbot_by_slug(session: Session, slug: str) -> Optional[Chatbot]:
    return session.exec(select(Chatbot).where(Chatbot.slug == slug)).first()


def list_chatbots(session: Session, *, user_id: Optional[uuid.UUID] = None) -> list[Chatbot]:
    statement = select(Chatbot).where(Chatbot.deleted_at.is_(None))
    if user_id:
        statement = statement.where(Chatbot.user_id == user_id)
    return list(session.exec(statement).all())


def update_chatbot(session: Session, chatbot: Chatbot, updates: Dict[str, Any]) -> Chatbot:
    for key, value in updates.items():
        if value is None:
            continue
        if key == "slug":
            value = _unique_slug(session, str(value))
        setattr(chatbot, key, value)
    chatbot.updated_at = datetime.now(timezone.utc)
    chatbot.config_version = (chatbot.config_version or 1) + 1
    session.add(chatbot)
    session.commit()
    session.refresh(chatbot)
    return chatbot


def archive_chatbot(session: Session, chatbot: Chatbot) -> Chatbot:
    chatbot.status = "archived"
    chatbot.deleted_at = datetime.now(timezone.utc)
    chatbot.updated_at = datetime.now(timezone.utc)
    session.add(chatbot)
    session.commit()
    session.refresh(chatbot)
    return chatbot


def _get_or_create_settings(
    session: Session,
    *,
    model: Type[_SETTINGS_T],
    chatbot_id: uuid.UUID,
) -> _SETTINGS_T:
    existing = session.exec(select(model).where(model.chatbot_id == chatbot_id)).first()
    if existing:
        return existing
    created = model(chatbot_id=chatbot_id)  # type: ignore[arg-type]
    session.add(created)
    session.commit()
    session.refresh(created)
    return created


def get_or_create_ui_settings(session: Session, chatbot_id: uuid.UUID) -> ChatbotUISettings:
    return _get_or_create_settings(session, model=ChatbotUISettings, chatbot_id=chatbot_id)


def get_or_create_behavior_settings(session: Session, chatbot_id: uuid.UUID) -> ChatbotBehaviorSettings:
    return _get_or_create_settings(session, model=ChatbotBehaviorSettings, chatbot_id=chatbot_id)


def get_or_create_window_settings(session: Session, chatbot_id: uuid.UUID) -> ChatbotWindowSettings:
    return _get_or_create_settings(session, model=ChatbotWindowSettings, chatbot_id=chatbot_id)


def get_or_create_limits(session: Session, chatbot_id: uuid.UUID) -> ChatbotLimits:
    return _get_or_create_settings(session, model=ChatbotLimits, chatbot_id=chatbot_id)


def get_or_create_analytics_settings(session: Session, chatbot_id: uuid.UUID) -> ChatbotAnalyticsSettings:
    return _get_or_create_settings(session, model=ChatbotAnalyticsSettings, chatbot_id=chatbot_id)


def update_settings(session: Session, settings_obj: _SETTINGS_T, updates: Dict[str, Any]) -> _SETTINGS_T:
    for key, value in updates.items():
        if value is None:
            continue
        setattr(settings_obj, key, value)
    session.add(settings_obj)
    session.commit()
    session.refresh(settings_obj)
    return settings_obj


def get_or_create_conversation(
    session: Session,
    *,
    chatbot_id: uuid.UUID,
    session_id: str,
    user_identifier: Optional[str] = None,
) -> ChatbotConversation:
    existing = session.exec(
        select(ChatbotConversation).where(
            ChatbotConversation.chatbot_id == chatbot_id,
            ChatbotConversation.session_id == session_id,
        )
    ).first()
    if existing:
        if user_identifier and not existing.user_identifier:
            existing.user_identifier = user_identifier
            session.add(existing)
            session.commit()
            session.refresh(existing)
        return existing

    conversation = ChatbotConversation(
        chatbot_id=chatbot_id,
        session_id=session_id,
        user_identifier=user_identifier,
    )
    session.add(conversation)
    session.commit()
    session.refresh(conversation)
    return conversation


def add_message(
    session: Session,
    *,
    conversation_id: uuid.UUID,
    role: str,
    content: str,
    token_count: Optional[int] = None,
    response_time_ms: Optional[int] = None,
) -> ChatbotMessage:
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


def list_conversations(session: Session, *, chatbot_id: uuid.UUID, limit: int = 50, offset: int = 0) -> list[ChatbotConversation]:
    statement = (
        select(ChatbotConversation)
        .where(ChatbotConversation.chatbot_id == chatbot_id)
        .order_by(ChatbotConversation.started_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(session.exec(statement).all())


def list_messages(session: Session, *, conversation_id: uuid.UUID, limit: int = 200, offset: int = 0) -> list[ChatbotMessage]:
    statement = (
        select(ChatbotMessage)
        .where(ChatbotMessage.conversation_id == conversation_id)
        .order_by(ChatbotMessage.created_at.asc())
        .offset(offset)
        .limit(limit)
    )
    return list(session.exec(statement).all())
