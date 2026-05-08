from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ChatbotCreateRequest(BaseModel):
    name: str
    slug: Optional[str] = None

    welcome_message: Optional[str] = None
    tooltip_text: Optional[str] = None
    input_placeholder: Optional[str] = None

    model_name: Optional[str] = None
    model_provider: Optional[str] = None
    temperature: float = 0.7
    top_p: float = 1.0
    max_tokens: int = 1000


class ChatbotUpdateRequest(BaseModel):
    name: Optional[str] = None
    slug: Optional[str] = None
    status: Optional[str] = None

    welcome_message: Optional[str] = None
    tooltip_text: Optional[str] = None
    input_placeholder: Optional[str] = None

    model_name: Optional[str] = None
    model_provider: Optional[str] = None
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    max_tokens: Optional[int] = None


class ChatbotResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    slug: str
    api_key: str
    status: str
    config_version: int
    created_at: datetime
    updated_at: datetime

    welcome_message: Optional[str] = None
    tooltip_text: Optional[str] = None
    input_placeholder: Optional[str] = None

    model_name: Optional[str] = None
    model_provider: Optional[str] = None
    temperature: float
    top_p: float
    max_tokens: int


class ChatbotUISettingsUpdate(BaseModel):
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
    rtl_mode: Optional[bool] = None
    hide_tooltip: Optional[bool] = None
    hide_feedback_button: Optional[bool] = None
    enable_copy_button: Optional[bool] = None
    remove_branding: Optional[bool] = None


class ChatbotBehaviorSettingsUpdate(BaseModel):
    tone: Optional[str] = None
    language_proficiency: Optional[str] = None
    personality_traits: Optional[str] = None
    humor_level: Optional[str] = None
    emotional_expression: Optional[str] = None
    response_complexity: Optional[str] = None
    input_language: Optional[str] = None
    output_language: Optional[str] = None
    response_source: Optional[str] = None
    enable_advanced_reasoning: Optional[bool] = None
    system_role: Optional[str] = None
    persona_prompt: Optional[str] = None
    disable_auto_suggest_questions: Optional[bool] = None
    show_typing_indicator: Optional[bool] = None
    allow_file_upload: Optional[bool] = None
    allow_voice_to_text: Optional[bool] = None
    no_answer_message: Optional[str] = None


class ChatbotWindowSettingsUpdate(BaseModel):
    auto_open_mode: Optional[str] = None
    auto_open_delay_seconds: Optional[int] = None
    default_open_state: Optional[bool] = None
    thinking_message: Optional[str] = None
    provider_error_message: Optional[str] = None
    moderation_block_message: Optional[str] = None


class ChatbotLimitsUpdate(BaseModel):
    monthly_message_limit: Optional[int] = None
    max_tokens_per_message: Optional[int] = None
    rate_limit_per_minute: Optional[int] = None
    allowed_domains: Optional[Dict[str, Any]] = None


class ChatbotAnalyticsSettingsUpdate(BaseModel):
    enable_analytics: Optional[bool] = None
    store_conversations: Optional[bool] = None
    anonymize_user_data: Optional[bool] = None
    retention_days: Optional[int] = None


class ChatbotConversationResponse(BaseModel):
    id: uuid.UUID
    chatbot_id: uuid.UUID
    session_id: str
    user_identifier: Optional[str] = None
    started_at: datetime
    ended_at: Optional[datetime] = None
    is_resolved: bool


class ChatbotMessageResponse(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    created_at: datetime


class WidgetChatRequest(BaseModel):
    message: str = Field(default="")
    session_id: Optional[str] = None
    user_identifier: Optional[str] = None
    model: Optional[str] = None


class WidgetChatResponse(BaseModel):
    chatbot_id: uuid.UUID
    session_id: str
    conversation_id: uuid.UUID
    channel_name: str
