import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.chatbot import Chatbot


class ChatbotAnalyticsSettings(Base):
    __tablename__ = "chatbot_analytics_settings"
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, primary_key=True, nullable=False)
    chatbot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chatbots.id"), unique=True, nullable=False
    )
    enable_analytics: Mapped[bool] = mapped_column(default=True, nullable=False)
    store_conversations: Mapped[bool] = mapped_column(default=True, nullable=False)
    retention_days: Mapped[Optional[int]] = mapped_column(default=None, nullable=True)
    chatbot: Mapped[Optional["Chatbot"]] = relationship(back_populates="analytics_settings")
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
