# app/schemas/chatbot_ui.py

from typing import Optional
import uuid
from pydantic import BaseModel, ConfigDict


# =========================================================
# RESPONSE MODEL
# =========================================================

class ChatbotUIResponse(BaseModel):
    id: uuid.UUID
    chatbot_id: uuid.UUID

    # Only expose editable colors
    primary_color: Optional[str]
    text_color: Optional[str]

    # Branding
    brand_welcome_message: Optional[str]
    brand_logo_url: Optional[str]

    hide_tooltip: bool
    tooltip_text: Optional[str]

    font_size: Optional[int]
    font_family: Optional[str]

    chat_height: Optional[int]
    chat_width: Optional[int]
    chat_icon_size: Optional[int]

    chat_button_icon_url: Optional[str]
    agent_avatar_url: Optional[str]

    allow_file_upload: bool
    allow_voice_to_text: bool
    input_placeholder: Optional[str]

    default_tab: Optional[str]
    show_window_expand_collapse: bool
    show_feedback_button: bool
    show_copy_button: bool
    show_chat_menu: bool

    allow_chat_conversation_share: bool
    allow_chat_conversation_clear: bool
    allow_chat_conversation_delete: bool
    show_typing_indicator: bool

    agent_default_message: Optional[str]

    auto_open_mode: str
    auto_open_delay_seconds: Optional[int]

    rtl_mode: bool
    remove_branding: bool

    model_config = ConfigDict(from_attributes=True)


# =========================================================
# UPDATE REQUEST (FormData Compatible)
# =========================================================

class ChatbotUIUpdateRequest(BaseModel):

    primary_color: Optional[str] = None
    text_color: Optional[str] = None

    brand_welcome_message: Optional[str] = None
    brand_logo_url: Optional[str] = None

    hide_tooltip: Optional[bool] = None
    tooltip_text: Optional[str] = None

    font_size: Optional[int] = None
    font_family: Optional[str] = None

    chat_height: Optional[int] = None
    chat_width: Optional[int] = None
    chat_icon_size: Optional[int] = None

    chat_button_icon_url: Optional[str] = None
    agent_avatar_url: Optional[str] = None

    allow_file_upload: Optional[bool] = None
    allow_voice_to_text: Optional[bool] = None
    input_placeholder: Optional[str] = None

    default_tab: Optional[str] = None
    show_window_expand_collapse: Optional[bool] = None
    show_feedback_button: Optional[bool] = None
    show_copy_button: Optional[bool] = None
    show_chat_menu: Optional[bool] = None

    allow_chat_conversation_share: Optional[bool] = None
    allow_chat_conversation_clear: Optional[bool] = None
    allow_chat_conversation_delete: Optional[bool] = None
    show_typing_indicator: Optional[bool] = None

    agent_default_message: Optional[str] = None

    auto_open_mode: Optional[str] = None
    auto_open_delay_seconds: Optional[int] = None

    rtl_mode: Optional[bool] = None
    remove_branding: Optional[bool] = None