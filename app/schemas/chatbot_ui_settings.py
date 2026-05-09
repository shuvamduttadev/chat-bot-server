import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING
from sqlalchemy.orm import Mapped
from sqlmodel import SQLModel, Field, Relationship, JSON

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

    brand_welcome_message: Optional[str] = None
    brand_logo_url: Optional[str] = None

    hide_tooltip: bool = Field(default=False)
    tooltip_text: Optional[str] = None

    font_size: Optional[int] = None
    font_family: Optional[str] = None

    chat_height: Optional[int] = None
    chat_width: Optional[int] = None
    chat_icon_size: Optional[int] = None

    chat_button_icon_url: Optional[str] = None
    # user_avatar_url: Optional[str] = None
    agent_avatar_url: Optional[str] = None

    allow_file_upload: bool = Field(default=False)
    allow_voice_to_text: bool = Field(default=False)
    input_placeholder: Optional[str] = None

    default_tab: Optional[str] = 'home'
    show_window_expand_collapse: bool = Field(default=True)
    show_feedback_button: bool = Field(default=False)
    show_copy_button: bool = Field(default=True)
    show_chat_menu: bool = Field(default=True)
    allow_chat_conversation_share: bool = Field(default=False)
    allow_chat_conversation_clear: bool = Field(default=True)
    allow_chat_conversation_delete: bool = Field(default=True)
    show_typing_indicator: bool = Field(default=True)
    agent_default_message: Optional[str] = None

    auto_open_mode: str = Field(default="disabled")  # disabled / instant / delayed
    auto_open_delay_seconds: Optional[int] = None

    rtl_mode: bool = Field(default=False)
    remove_branding: bool = Field(default=False)

    chatbot: Optional["Chatbot"] = Relationship(back_populates="ui_settings")  # type: ignore