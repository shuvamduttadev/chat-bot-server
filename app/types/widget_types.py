import uuid
from typing import Optional, Any
from pydantic import BaseModel


class WidgetRegisterRequest(BaseModel):
    chatbot_id: uuid.UUID

class WidgetRegisterResponse(BaseModel):
    widget_id: uuid.UUID
    chatbot_id: uuid.UUID
    widget_token: str
    expires_at: int
    chatbot: Any
    ui: Any
    conversations: list["ConversationListItem"]


class WidgetVerifyResponse(BaseModel):
    widget_id: Optional[uuid.UUID] = None
    is_valid: bool




class ConversationStartRequest(BaseModel):
    chatbot_id: uuid.UUID


class ConversationStartResponse(BaseModel):
    conversation_id: uuid.UUID


class ConversationListItem(BaseModel):
    id: uuid.UUID
    chatbot_id: uuid.UUID
    title: Optional[str] = None
    status: str
    started_at: int
    last_message_at: Optional[int] = None
    ended_at: Optional[int] = None


class MessageSendRequest(BaseModel):
    chatbot_id: uuid.UUID
    conversation_id: uuid.UUID
    message: str


class MessageSendResponse(BaseModel):
    message_id: uuid.UUID
    status: str


class ConversationListResponse(BaseModel):
    conversations: list[ConversationListItem]

