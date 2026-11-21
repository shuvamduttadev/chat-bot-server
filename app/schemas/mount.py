import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class MountRequest(BaseModel):
    parent_origin: str | None = Field(default=None, max_length=255)


class ChatbotPublic(BaseModel):
    id: uuid.UUID
    agent_name: str
    agent_avatar: str | None
    instructions: str
    welcome_message: str | None


class WidgetPublic(BaseModel):
    id: uuid.UUID


class SessionPublic(BaseModel):
    id: uuid.UUID
    is_new: bool
    expires_at: datetime


class MessagePublic(BaseModel):
    id: uuid.UUID
    role: str
    content: str
    sources: list[object] | None
    created_at: datetime


class MountResponse(BaseModel):
    chatbot: ChatbotPublic
    widget: WidgetPublic
    session: SessionPublic
    is_returning_visitor: bool
    messages: list[MessagePublic]
