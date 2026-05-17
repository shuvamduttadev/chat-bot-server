import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING
from sqlalchemy.orm import Mapped
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Column, SQLModel, Field, Relationship, JSON

if TYPE_CHECKING:
    from app.schemas.chatbot_conversations import ChatbotConversation

class ChatbotMessage(SQLModel, table=True):
    __tablename__ = "chatbot_messages"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    conversation_id: uuid.UUID = Field(foreign_key="chatbot_conversations.id", index=True)
    role: str  # user | assistant
    content: Optional[str] = None  # nullable — message might be attachment only

    is_complete: bool = Field(default=False)

    # attachments
    attachments: Optional[list[dict]] = Field(default=None, sa_column=Column(JSONB))

    # feedback — only relevant when role = assistant
    feedback: Optional[str] = None  # liked | disliked | null
    feedback_at: Optional[datetime] = None

    # performance
    token_count: Optional[int] = None
    response_time_ms: Optional[int] = None

    # moderation
    moderation_flagged: bool = Field(default=False)
    moderation_score: Optional[float] = None

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))