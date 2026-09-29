# app/services/chatbot_ui_services.py

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.chatbot import Chatbot
from app.models.chatbot_ui_settings import ChatbotUISettings
from app.schemas.chatbot_ui_types import ChatbotUIUpdateRequest

# ============================================================
# Utilities
# ============================================================


def _utc_now():
    return datetime.now(timezone.utc)


def _hex_to_rgb(hex_color: str):
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))


def _rgb_to_hex(rgb):
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def _darken_color(hex_color: str, factor: float = 0.8):
    r, g, b = _hex_to_rgb(hex_color)
    r = int(r * factor)
    g = int(g * factor)
    b = int(b * factor)
    return _rgb_to_hex((r, g, b))


def _lighten_color(hex_color: str, factor: float = 1.2):
    r, g, b = _hex_to_rgb(hex_color)
    r = min(255, int(r * factor))
    g = min(255, int(g * factor))
    b = min(255, int(b * factor))
    return _rgb_to_hex((r, g, b))


# ============================================================
# CRUD
# ============================================================


def get_ui_settings(
    session: Session,
    chatbot_id: uuid.UUID,
) -> Optional[ChatbotUISettings]:

    statement = select(ChatbotUISettings).where(ChatbotUISettings.chatbot_id == chatbot_id)

    return session.scalars(statement).first()


def get_or_create_ui_settings(
    session: Session,
    chatbot_id: uuid.UUID,
) -> ChatbotUISettings:

    settings = get_ui_settings(session, chatbot_id)

    if settings:
        return settings

    settings = ChatbotUISettings(chatbot_id=chatbot_id)

    session.add(settings)
    session.commit()
    session.refresh(settings)

    return settings


# ============================================================
# Update with Auto Color Generation
# ============================================================
def update_ui_settings(
    session: Session,
    chatbot: Chatbot,
    payload: ChatbotUIUpdateRequest,
) -> ChatbotUISettings:

    # 🔹 get or create here
    settings = get_or_create_ui_settings(session, chatbot.id)

    # 🔹 Update all fields dynamically
    update_data = payload.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(settings, field, value)

    # 🔹 Generate derived colors if primary/text changed
    if payload.primary_color:
        settings.primary_color_dark = _darken_color(payload.primary_color, 0.75)
        settings.primary_color_light = _lighten_color(payload.primary_color, 1.4)
        settings.border_color = _lighten_color(payload.primary_color, 1.2)
        settings.border_color_dark = _darken_color(payload.primary_color, 0.75)

    if payload.text_color:
        settings.text_color_dark = payload.text_color
        settings.text_color_light = _lighten_color(payload.text_color, 1.4)

    chatbot.config_version = (chatbot.config_version or 1) + 1
    chatbot.updated_at = _utc_now()

    session.commit()
    session.refresh(settings)

    return settings
