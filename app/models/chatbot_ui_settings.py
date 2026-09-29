import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.chatbot import Chatbot


class ChatbotUISettings(Base):
    __tablename__ = "chatbot_ui_settings"
    id: Mapped[Optional[uuid.UUID]] = mapped_column(
        default=uuid.uuid4, primary_key=True, nullable=False
    )
    chatbot_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("chatbots.id"), default=None, unique=True, nullable=True
    )
    primary_color: Mapped[Optional[str]] = mapped_column(default="#2563EB", nullable=True)
    primary_color_dark: Mapped[Optional[str]] = mapped_column(default="#1E40AF", nullable=True)
    primary_color_light: Mapped[Optional[str]] = mapped_column(default="#DBEAFE", nullable=True)
    surface_color: Mapped[Optional[str]] = mapped_column(default="#FFF9F5", nullable=True)
    border_color: Mapped[Optional[str]] = mapped_column(default="#BFDBFE", nullable=True)
    border_color_dark: Mapped[Optional[str]] = mapped_column(default="#1E40AF", nullable=True)
    text_color: Mapped[Optional[str]] = mapped_column(default="#0F172A", nullable=True)
    text_color_dark: Mapped[Optional[str]] = mapped_column(default="#334155", nullable=True)
    text_color_light: Mapped[Optional[str]] = mapped_column(default="#94A3B8", nullable=True)
    brand_welcome_message: Mapped[Optional[str]] = mapped_column(
        default="Hello How can I help you?", nullable=True
    )
    brand_logo: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    tooltip_show: Mapped[Optional[bool]] = mapped_column(default=False, nullable=True)
    tooltip_text: Mapped[Optional[str]] = mapped_column(default="Chat with us", nullable=True)
    font_size: Mapped[Optional[int]] = mapped_column(default=14, nullable=True)
    font_family: Mapped[Optional[str]] = mapped_column(default="Inter", nullable=True)
    chat_window_height: Mapped[Optional[int]] = mapped_column(default=720, nullable=True)
    chat_window_width: Mapped[Optional[int]] = mapped_column(default=420, nullable=True)
    chat_button_size: Mapped[Optional[int]] = mapped_column(default=56, nullable=True)
    chat_button_icon: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    allow_file_upload: Mapped[Optional[bool]] = mapped_column(default=False, nullable=True)
    allow_voice_to_text: Mapped[Optional[bool]] = mapped_column(default=False, nullable=True)
    input_placeholder: Mapped[Optional[str]] = mapped_column(
        default="Type your message...", nullable=True
    )
    default_tab: Mapped[Optional[str]] = mapped_column(default="home", nullable=True)
    show_window_expand_button: Mapped[Optional[bool]] = mapped_column(default=True, nullable=True)
    show_feedback_button: Mapped[Optional[bool]] = mapped_column(default=False, nullable=True)
    show_copy_button: Mapped[Optional[bool]] = mapped_column(default=False, nullable=True)
    show_chat_menu: Mapped[Optional[bool]] = mapped_column(default=False, nullable=True)
    allow_chat_conversation_share: Mapped[Optional[bool]] = mapped_column(
        default=False, nullable=True
    )
    allow_chat_conversation_clear: Mapped[Optional[bool]] = mapped_column(
        default=False, nullable=True
    )
    allow_chat_conversation_delete: Mapped[Optional[bool]] = mapped_column(
        default=False, nullable=True
    )
    show_typing_indicator: Mapped[Optional[bool]] = mapped_column(default=True, nullable=True)
    agent_avatar_logo: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    agent_default_message: Mapped[Optional[str]] = mapped_column(
        default="How can I assist you today?", nullable=True
    )
    auto_open_mode: Mapped[Optional[str]] = mapped_column(default="disabled", nullable=True)
    auto_open_delay_seconds: Mapped[Optional[int]] = mapped_column(default=0, nullable=True)
    rtl_mode: Mapped[Optional[bool]] = mapped_column(default=False, nullable=True)
    remove_branding: Mapped[Optional[bool]] = mapped_column(default=False, nullable=True)
    created_at: Mapped[Optional[datetime]] = mapped_column(
        default=lambda: datetime.now(timezone.utc), nullable=True
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=True,
    )
    chatbot: Mapped[Optional["Chatbot"]] = relationship(back_populates="ui_settings")
