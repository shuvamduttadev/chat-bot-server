import uuid
from typing import Optional, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship

if TYPE_CHECKING:
    from app.schemas.chatbot import Chatbot


class ChatbotUISettings(SQLModel, table=True):
    __tablename__ = "chatbot_ui_settings"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", unique=True)

    # =========================================================
    # 🎨 Colors (Sky Blue Theme)
    # =========================================================

    primary_color: str = Field(default="#0EA5E9")        # Sky Blue
    primary_dark_color: str = Field(default="#0369A1")   # Darker Blue
    accent_color: str = Field(default="#E0F2FE")         # Light Sky
    surface_color: str = Field(default="#FFFFFF")
    surface_alt_color: str = Field(default="#F0F9FF")
    border_color: str = Field(default="#BAE6FD")
    text_color: str = Field(default="#1E293B")                  # Blank as requested
    muted_text_color: str = Field(default="#64748B")

    # =========================================================
    # 🏷 Branding
    # =========================================================

    brand_welcome_message: str = Field(default="Hello 👋 How can I help you?")
    brand_logo_url: Optional[str] = None

    # =========================================================
    # 💬 Tooltip
    # =========================================================

    hide_tooltip: bool = Field(default=False)
    tooltip_text: str = Field(default="Chat with us")

    # =========================================================
    # 🔤 Typography
    # =========================================================

    font_size: int = Field(default=14)
    font_family: str = Field(default="Inter")

    # =========================================================
    # 📐 Widget Dimensions
    # =========================================================

    chat_height: int = Field(default=720)
    chat_width: int = Field(default=420)
    chat_icon_size: int = Field(default=56)

    chat_button_icon_url: Optional[str] = None
    agent_avatar_url: Optional[str] = None

    # =========================================================
    # ⚙ Features
    # =========================================================

    allow_file_upload: bool = Field(default=True)
    allow_voice_to_text: bool = Field(default=True)
    input_placeholder: str = Field(default="Type your message...")

    default_tab: str = Field(default="home")

    show_window_expand_collapse: bool = Field(default=True)
    show_feedback_button: bool = Field(default=True)
    show_copy_button: bool = Field(default=True)
    show_chat_menu: bool = Field(default=True)

    allow_chat_conversation_share: bool = Field(default=False)
    allow_chat_conversation_clear: bool = Field(default=True)
    allow_chat_conversation_delete: bool = Field(default=True)

    show_typing_indicator: bool = Field(default=True)
    agent_default_message: str = Field(default="How can I assist you today?")

    # =========================================================
    # 🚀 Auto Open
    # =========================================================

    auto_open_mode: str = Field(default="disabled")  # disabled | instant | delayed
    auto_open_delay_seconds: int = Field(default=0)

    # =========================================================
    # 🌍 Layout
    # =========================================================

    rtl_mode: bool = Field(default=False)
    remove_branding: bool = Field(default=False)

    # =========================================================
    # Relationship
    # =========================================================

    chatbot: Optional["Chatbot"] = Relationship(
        back_populates="ui_settings"
    )