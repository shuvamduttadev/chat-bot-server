import uuid
from typing import Optional, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship
from datetime import datetime, timezone

if TYPE_CHECKING:
    from app.schemas.chatbot import Chatbot


class ChatbotUISettings(SQLModel, table=True):
    __tablename__ = "chatbot_ui_settings"

    id: Optional[uuid.UUID] = Field(
        default_factory=uuid.uuid4,
        primary_key=True
    )

    chatbot_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="chatbots.id",
        unique=True
    )

    primary_color: Optional[str] = Field(default="#2563EB")
    primary_color_dark: Optional[str] = Field(default="#1E40AF")
    primary_color_light: Optional[str] = Field(default="#DBEAFE")

    surface_color: Optional[str] = Field(default="#FFF9F5")

    border_color: Optional[str] = Field(default="#BFDBFE")
    border_color_dark: Optional[str] = Field(default="#1E40AF")

    text_color: Optional[str] = Field(default="#0F172A")
    text_color_dark: Optional[str] = Field(default="#334155")
    text_color_light: Optional[str] = Field(default="#94A3B8")

    brand_welcome_message: Optional[str] = Field(
        default="Hello How can I help you?"
    )

    brand_logo: Optional[str] = Field(default=None)

    tooltip_show: Optional[bool] = Field(default=False)
    tooltip_text: Optional[str] = Field(default="Chat with us")

    font_size: Optional[int] = Field(default=14)
    font_family: Optional[str] = Field(default="Inter")

    chat_window_height: Optional[int] = Field(default=720)
    chat_window_width: Optional[int] = Field(default=420)

    chat_button_size: Optional[int] = Field(default=56)
    chat_button_icon: Optional[str] = Field(default=None)

    allow_file_upload: Optional[bool] = Field(default=False)
    allow_voice_to_text: Optional[bool] = Field(default=False)

    input_placeholder: Optional[str] = Field(
        default="Type your message..."
    )

    default_tab: Optional[str] = Field(default="home")
    # enabled_tabs: Optional[list[str]] = Field(default_factory=lambda: ["home", "knowledge_base", "contact"])

    show_window_expand_button: Optional[bool] = Field(default=True)
    show_feedback_button: Optional[bool] = Field(default=False)
    show_copy_button: Optional[bool] = Field(default=False)
    show_chat_menu: Optional[bool] = Field(default=False)

    allow_chat_conversation_share: Optional[bool] = Field(default=False)
    allow_chat_conversation_clear: Optional[bool] = Field(default=False)
    allow_chat_conversation_delete: Optional[bool] = Field(default=False)

    show_typing_indicator: Optional[bool] = Field(default=True)

    agent_avatar_logo: Optional[str] = Field(default=None)

    agent_default_message: Optional[str] = Field(
        default="How can I assist you today?"
    )

    auto_open_mode: Optional[str] = Field(
        default="disabled"
    )  # disabled | instant | delayed

    auto_open_delay_seconds: Optional[int] = Field(default=0)

    rtl_mode: Optional[bool] = Field(default=False)
    remove_branding: Optional[bool] = Field(default=False)

    created_at: Optional[datetime] = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    updated_at: Optional[datetime] = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column_kwargs={
            "onupdate": lambda: datetime.now(timezone.utc)
        }
    )

    chatbot: Optional["Chatbot"] = Relationship(
        back_populates="ui_settings"
    )