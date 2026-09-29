import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.chatbot import Chatbot


class ChatbotLimits(Base):
    __tablename__ = "chatbot_limits"
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, primary_key=True, nullable=False)
    chatbot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chatbots.id"), unique=True, nullable=False
    )
    is_unlimited: Mapped[bool] = mapped_column(default=False, nullable=False)
    monthly_message_limit: Mapped[Optional[int]] = mapped_column(default=1000, nullable=True)
    monthly_token_limit: Mapped[Optional[int]] = mapped_column(default=None, nullable=True)
    max_token: Mapped[Optional[int]] = mapped_column(default=None, nullable=True)
    rate_limit_per_minute: Mapped[Optional[int]] = mapped_column(default=None, nullable=True)
    rate_limit_strategy: Mapped[str] = mapped_column(
        String(20), server_default="ip", default="ip", nullable=True
    )
    max_file_size_mb: Mapped[int] = mapped_column(default=5, nullable=False)
    max_files_per_message: Mapped[int] = mapped_column(default=3, nullable=False)
    chatbot: Mapped[Optional["Chatbot"]] = relationship(back_populates="limits")
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
