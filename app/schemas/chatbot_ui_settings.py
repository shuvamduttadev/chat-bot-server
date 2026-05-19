import uuid
from typing import Optional, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship
from datetime import datetime, timezone
if TYPE_CHECKING:
    from app.schemas.chatbot import Chatbot


class ChatbotUISettings(SQLModel, table=True):
    __tablename__ = "chatbot_ui_settings"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", unique=True)

    primary_color: str = Field(default="#2563EB")        # Blue
    primary_color_dark: str = Field(default="#1E40AF")   # 20-30% darker
    primary_color_light: str = Field(default="#DBEAFE")  # 85-90% lighter tint
    surface_color: str = Field(default="#FFF9F5")        # Keep as is
    border_color: str = Field(default="#BFDBFE")         # Soft tint from primary
    border_color_dark: str = Field(default="#1E40AF")    # Mid shade of primary
    text_color: str = Field(default="#0F172A")           # User input
    text_color_dark: str = Field(default="#334155")      # Slightly lighter
    text_color_light: str = Field(default="#94A3B8")     # Muted text shade

    brand_welcome_message: str = Field(default="Hello How can I help you?")
    brand_logo: Optional[str] = None

    tooltip_show: bool = Field(default=False)
    tooltip_text: str = Field(default="Chat with us")

    font_size: int = Field(default=14)
    font_family: str = Field(default="Inter")

    chat_window_height: int = Field(default=720)
    chat_window_width: int = Field(default=420)
    chat_button_size: int = Field(default=56)
    chat_button_icon: Optional[str] = None

    allow_file_upload: bool = Field(default=True)
    allow_voice_to_text: bool = Field(default=True)
    input_placeholder: str = Field(default="Type your message...")

    default_tab: str = Field(default="home")

    show_window_expand_button: bool = Field(default=True)
    show_feedback_button: bool = Field(default=True)
    show_copy_button: bool = Field(default=True)
    show_chat_menu: bool = Field(default=True)

    allow_chat_conversation_share: bool = Field(default=False)
    allow_chat_conversation_clear: bool = Field(default=True)
    allow_chat_conversation_delete: bool = Field(default=True)

    show_typing_indicator: bool = Field(default=True)
    agent_avatar_logo: Optional[str] = None
    agent_default_message: str = Field(default="How can I assist you today?")

    auto_open_mode: str = Field(default="disabled")  # disabled | instant | delayed
    auto_open_delay_seconds: int = Field(default=0)

    rtl_mode: bool = Field(default=False)
    remove_branding: bool = Field(default=False)

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column_kwargs={"onupdate": lambda: datetime.now(timezone.utc)}
    )

    chatbot: Optional["Chatbot"] = Relationship(back_populates="ui_settings")

    # =========================================================================
    # Property Getters/Setters to Map API Model fields to DB Columns
    # =========================================================================

    @property
    def brand_logo_url(self) -> Optional[str]:
        return self.brand_logo

    @brand_logo_url.setter
    def brand_logo_url(self, value: Optional[str]):
        self.brand_logo = value

    @property
    def hide_tooltip(self) -> bool:
        return not self.tooltip_show

    @hide_tooltip.setter
    def hide_tooltip(self, value: bool):
        self.tooltip_show = not value

    @property
    def chat_height(self) -> int:
        return self.chat_window_height

    @chat_height.setter
    def chat_height(self, value: int):
        self.chat_window_height = value

    @property
    def chat_width(self) -> int:
        return self.chat_window_width

    @chat_width.setter
    def chat_width(self, value: int):
        self.chat_window_width = value

    @property
    def chat_icon_size(self) -> int:
        return self.chat_button_size

    @chat_icon_size.setter
    def chat_icon_size(self, value: int):
        self.chat_button_size = value

    @property
    def chat_button_icon_url(self) -> Optional[str]:
        return self.chat_button_icon

    @chat_button_icon_url.setter
    def chat_button_icon_url(self, value: Optional[str]):
        self.chat_button_icon = value

    @property
    def agent_avatar_url(self) -> Optional[str]:
        return self.agent_avatar_logo

    @agent_avatar_url.setter
    def agent_avatar_url(self, value: Optional[str]):
        self.agent_avatar_logo = value

    @property
    def show_window_expand_collapse(self) -> bool:
        return self.show_window_expand_button

    @show_window_expand_collapse.setter
    def show_window_expand_collapse(self, value: bool):
        self.show_window_expand_button = value
