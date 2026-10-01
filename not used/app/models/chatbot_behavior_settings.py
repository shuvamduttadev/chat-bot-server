import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.chatbot import Chatbot


class ChatbotBehaviorSettings(Base):
    __tablename__ = "chatbot_behavior_settings"
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, primary_key=True, nullable=False)
    chatbot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chatbots.id"), unique=True, nullable=False
    )
    tone: Mapped[Optional[str]] = mapped_column(default="default", nullable=True)
    language_proficiency: Mapped[Optional[str]] = mapped_column(default="default", nullable=True)
    personality_traits: Mapped[Optional[str]] = mapped_column(default="default", nullable=True)
    humor_level: Mapped[Optional[str]] = mapped_column(default="default", nullable=True)
    emotional_expression: Mapped[Optional[str]] = mapped_column(default="default", nullable=True)
    response_complexity: Mapped[Optional[str]] = mapped_column(default="default", nullable=True)
    input_language: Mapped[Optional[str]] = mapped_column(default="default", nullable=True)
    output_language: Mapped[Optional[str]] = mapped_column(default="default", nullable=True)
    temperature: Mapped[float] = mapped_column(default=0.7, nullable=False)
    top_p: Mapped[float] = mapped_column(default=1.0, nullable=False)
    enable_advanced_reasoning: Mapped[bool] = mapped_column(default=False, nullable=False)
    system_role: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    persona_prompt: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    disable_auto_suggest_questions: Mapped[bool] = mapped_column(default=False, nullable=False)
    no_answer_message: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    chatbot: Mapped[Optional["Chatbot"]] = relationship(back_populates="behavior_settings")
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
