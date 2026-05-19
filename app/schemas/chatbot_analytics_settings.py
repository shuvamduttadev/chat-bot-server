import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING
from sqlalchemy.orm import Mapped
from sqlmodel import SQLModel, Field, Relationship

if TYPE_CHECKING:
    from app.schemas.chatbot import Chatbot

class ChatbotAnalyticsSettings(SQLModel, table=True):
    __tablename__ = "chatbot_analytics_settings"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", unique=True)

    enable_analytics: bool = Field(default=True)
    store_conversations: bool = Field(default=True)
    retention_days: Optional[int] = None

    chatbot: Optional["Chatbot"] = Relationship(back_populates="analytics_settings")  # type: ignore

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column_kwargs={"onupdate": lambda: datetime.now(timezone.utc)}
    )