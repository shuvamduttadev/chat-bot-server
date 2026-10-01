import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import JSON, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

if TYPE_CHECKING:
    pass

from sqlalchemy import Index


class ChatbotMessage(Base):
    __table_args__ = (
        Index("ix_messages_conversation_created", "conversation_id", "created_at", "id"),
    )
    __tablename__ = "chatbot_messages"
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, primary_key=True, nullable=False)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chatbot_conversations.id"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(nullable=False)
    content: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    attachments: Mapped[Optional[list[dict]]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), default=None, nullable=True
    )
    feedback: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    feedback_at: Mapped[Optional[datetime]] = mapped_column(default=None, nullable=True)
    token_count: Mapped[Optional[int]] = mapped_column(default=None, nullable=True)
    response_time_ms: Mapped[Optional[int]] = mapped_column(default=None, nullable=True)
    moderation_flagged: Mapped[bool] = mapped_column(default=False, nullable=False)
    moderation_score: Mapped[Optional[float]] = mapped_column(default=None, nullable=True)
    is_complete: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc), nullable=False
    )
