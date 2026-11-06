import uuid
from typing import Literal

from pydantic import BaseModel, Field


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=12000)


class ChatRequest(BaseModel):
    chatbot_id: uuid.UUID
    conversation_id: uuid.UUID | None = None
    message: str = Field(min_length=1, max_length=12000)
    history: list[Turn] = Field(default_factory=list, max_length=20)


class ChatbotConfig(BaseModel):
    status: Literal["active", "inactive"] = "active"
    model_name: str | None = None
    model_region: str | None = None


class Source(BaseModel):
    file_id: uuid.UUID
    chunk_id: uuid.UUID
    page: int | None = None
    score: float


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    answer: str
    sources: list[Source]
    tools_used: list[str]
