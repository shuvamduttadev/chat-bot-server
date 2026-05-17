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
    widget_id: uuid.UUID = Field(foreign_key="chatbot_widgets.id", index=True)  # MISSING — which device started this
    user_id: Optional[uuid.UUID] = Field(default=None, foreign_key="users.id", index=True)  # MISSING — null for guests

    title: Optional[str] = None  # MISSING — auto generated from first message
    status: str = Field(default="active")  # MISSING — active | closed | archived

    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_message_at: Optional[datetime] = None  # MISSING — updated after every message
    is_complete: bool = Field(default=True)
    ended_at: Optional[datetime] = None