from __future__ import annotations
import uuid
from datetime import datetime, timezone
from typing import Optional, List, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship

if TYPE_CHECKING:
    from app.schemas.chatbot_conversations import ChatbotConversation

class ChatbotMessage(SQLModel, table=True):
    __tablename__ = "chatbot_messages"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    conversation_id: uuid.UUID = Field(
        foreign_key="chatbot_conversations.id",
        index=True
    )

    role: str  # user / assistant / system
    content: str

    token_count: Optional[int] = None
    response_time_ms: Optional[int] = None

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    conversation: Optional[ChatbotConversation] = Relationship(back_populates="messages")  # type: ignore