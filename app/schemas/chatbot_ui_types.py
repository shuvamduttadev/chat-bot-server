# app/schemas/chatbot_ui.py

import uuid
from typing import Optional

from pydantic import BaseModel, ConfigDict, field_validator

# =========================================================
# RESPONSE MODEL
# =========================================================


class ChatbotUIResponse(BaseModel):
    id: uuid.UUID
    chatbot_id: uuid.UUID

    primary_color: str
    text_color: str

    brand_welcome_message: str
    brand_logo: Optional[str] = None

    tooltip_show: bool
    tooltip_text: str

    font_size: int
    font_family: str

    chat_window_height: int
    chat_window_width: int
    chat_button_size: int
    chat_button_icon: Optional[str] = None

    allow_file_upload: bool
    allow_voice_to_text: bool
    input_placeholder: str

    default_tab: str

    show_window_expand_button: bool
    show_feedback_button: bool
    show_copy_button: bool
    show_chat_menu: bool

    allow_chat_conversation_share: bool
    allow_chat_conversation_clear: bool
    allow_chat_conversation_delete: bool

    show_typing_indicator: bool

    agent_avatar_logo: Optional[str] = None
    agent_default_message: str

    auto_open_mode: str
    auto_open_delay_seconds: int

    rtl_mode: bool
    remove_branding: bool

    model_config = ConfigDict(from_attributes=True)


# =========================================================
# UPDATE REQUEST
# =========================================================


class ChatbotUIUpdateRequest(BaseModel):
    @field_validator("primary_color", "text_color")
    @classmethod
    def validate_color(cls, value):
        if value is not None:
            import re

            if not re.fullmatch(r"#?[0-9a-fA-F]{6}", value):
                raise ValueError("Use a six-digit hexadecimal color, for example #2563EB")
        return value

    primary_color: Optional[str] = None
    text_color: Optional[str] = None

    brand_welcome_message: Optional[str] = None
    brand_logo: Optional[str] = None

    tooltip_show: Optional[bool] = None
    tooltip_text: Optional[str] = None

    font_size: Optional[int] = None
    font_family: Optional[str] = None

    chat_window_height: Optional[int] = None
    chat_window_width: Optional[int] = None

    chat_button_size: Optional[int] = None
    chat_button_icon: Optional[str] = None

    allow_file_upload: Optional[bool] = None
    allow_voice_to_text: Optional[bool] = None

    input_placeholder: Optional[str] = None

    default_tab: Optional[str] = None

    show_window_expand_button: Optional[bool] = None
    show_feedback_button: Optional[bool] = None
    show_copy_button: Optional[bool] = None
    show_chat_menu: Optional[bool] = None

    allow_chat_conversation_share: Optional[bool] = None
    allow_chat_conversation_clear: Optional[bool] = None
    allow_chat_conversation_delete: Optional[bool] = None

    show_typing_indicator: Optional[bool] = None

    agent_avatar_logo: Optional[str] = None
    agent_default_message: Optional[str] = None

    auto_open_mode: Optional[str] = None
    auto_open_delay_seconds: Optional[int] = None

    rtl_mode: Optional[bool] = None
    remove_branding: Optional[bool] = None

    model_config = ConfigDict(from_attributes=True)
