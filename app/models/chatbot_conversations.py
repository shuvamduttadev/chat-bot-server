import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

if TYPE_CHECKING:
    pass


class ChatbotConversation(Base):
    __tablename__ = "chatbot_conversations"
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, primary_key=True, nullable=False)
    chatbot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chatbots.id"), index=True, nullable=False
    )
    widget_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chatbot_widgets.id"), index=True, nullable=False
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("users.id"), default=None, index=True, nullable=True
    )
    title: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    status: Mapped[str] = mapped_column(default="active", nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc), nullable=False
    )
    last_message_at: Mapped[Optional[datetime]] = mapped_column(default=None, nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(default=None, nullable=True)
