from __future__ import annotations
import uuid
from datetime import datetime, timezone
from typing import Optional, List, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship

if TYPE_CHECKING:
    from app.schemas.chatbot import Chatbot

class ChatbotUISettings(SQLModel, table=True):
    __tablename__ = "chatbot_ui_settings"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", unique=True)

    primary_color: Optional[str] = None
    primary_dark_color: Optional[str] = None
    accent_color: Optional[str] = None
    surface_color: Optional[str] = None
    surface_alt_color: Optional[str] = None
    border_color: Optional[str] = None
    text_color: Optional[str] = None
    muted_text_color: Optional[str] = None

    font_size: Optional[int] = None
    chat_height: Optional[int] = None
    chat_icon_size: Optional[int] = None

    chat_button_icon_url: Optional[str] = None
    user_avatar_url: Optional[str] = None
    agent_avatar_url: Optional[str] = None

    rtl_mode: bool = Field(default=False)

    hide_tooltip: bool = Field(default=False)
    hide_feedback_button: bool = Field(default=False)
    enable_copy_button: bool = Field(default=True)

    remove_branding: bool = Field(default=False)

    chatbot: Optional[Chatbot] = Relationship(back_populates="ui_settings")  # type: ignore