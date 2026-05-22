import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ChatbotCreateRequest(BaseModel):
    name: str
    model_name: Optional[str] = None
    model_provider: Optional[str] = None


class ChatbotUpdateRequest(BaseModel):
    name: Optional[str] = None
    status: Optional[str] = None
    model_provider: Optional[str] = None
    model_name: Optional[str] = None
    model_region: Optional[str] = None
    config_version: Optional[int] = None
    auth_model: Optional[str] = None
    auth_api_url: Optional[str] = None
    allowed_origins: Optional[str] = None
    response_source: Optional[str] = None
    dynamic_user_fields: Optional[dict] = None


class ChatbotResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    api_key: str
    status: str
    model_provider: Optional[str] = None
    model_name: Optional[str] = None
    model_region: Optional[str] = None
    config_version: int
    auth_model: str
    auth_api_url: Optional[str] = None
    allowed_origins: Optional[str] = None
    response_source: str
    dynamic_user_fields: Optional[dict] = None
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime] = None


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
    tooltip_show: Optional[bool] = None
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
    content: Optional[str] = None
    attachments: Optional[list[dict]] = None
    feedback: Optional[str] = None
    feedback_at: Optional[datetime] = None
    is_complete: bool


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
