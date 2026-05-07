import uuid
from datetime import datetime, timezone
from typing import List, Optional, TYPE_CHECKING
from sqlalchemy.orm import Mapped
from sqlmodel import SQLModel, Field, Relationship

if TYPE_CHECKING:
    from app.schemas.chatbot_messages import ChatbotMessage

class ChatbotConversation(SQLModel, table=True):
    __tablename__ = "chatbot_conversations"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", index=True)

    session_id: str = Field(index=True)
    user_identifier: Optional[str] = None  # email / anonymous id

    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    ended_at: Optional[datetime] = None

    is_resolved: bool = Field(default=False)

    messages: List["ChatbotMessage"] = Relationship(back_populates="conversation")  # type: ignore