import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.chatbot import Chatbot


class ChatbotWidget(Base):
    __tablename__ = "chatbot_widgets"
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, primary_key=True, nullable=False)
    chatbot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chatbots.id"), index=True, nullable=False
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("users.id"), index=True, nullable=True
    )
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), default=None, nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    browser: Mapped[Optional[str]] = mapped_column(String(100), default=None, nullable=True)
    os: Mapped[Optional[str]] = mapped_column(String(100), default=None, nullable=True)
    region: Mapped[Optional[str]] = mapped_column(String(100), default=None, nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(10), default=None, nullable=True)
    is_blocked: Mapped[bool] = mapped_column(default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc), nullable=False
    )
    chatbot: Mapped[Optional["Chatbot"]] = relationship()
