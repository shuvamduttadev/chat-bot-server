import uuid
from typing import Optional
from pydantic import BaseModel


class WidgetRegisterRequest(BaseModel):
    chatbot_id: uuid.UUID


class WidgetRegisterResponse(BaseModel):
    widget_id: uuid.UUID
    chatbot_id: uuid.UUID
    widget_token: str
    expires_at: int


class WidgetVerifyResponse(BaseModel):
    widget_id: Optional[uuid.UUID] = None
    is_valid: bool


class ChatbotConfigColors(BaseModel):
    primary: str
    primaryDark: str
    accent: str
    surface: str
    surfaceAlt: str
    border: str
    text: str
    muted: str


class ChatbotConfigWidget(BaseModel):
    position: str
    width: int
    height: int
    expandedWidth: int
    expandedHeight: int
    autoOpen: bool
    autoOpenDelayMs: int


class ChatbotConfigFeatures(BaseModel):
    showExpandButton: bool
    showChatMenuButton: bool
    chatMenuOptions: list[str]
    showCopyButton: bool
    showFeedbackButtons: bool
    showAttachmentButton: bool
    showMicButton: bool


class ChatbotDetailsResponse(BaseModel):
    appId: str
    endpoint: str
    title: str
    subtitle: str | None = None
    logo: str | None = None
    greeting: str
    colors: ChatbotConfigColors
    widget: ChatbotConfigWidget
    features: ChatbotConfigFeatures

