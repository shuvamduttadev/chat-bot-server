from __future__ import annotations
import uuid
from datetime import datetime, timezone
from typing import Optional, List, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship

if TYPE_CHECKING:
    from app.schemas.chatbot import Chatbot

class ChatbotAnalyticsSettings(SQLModel, table=True):
    __tablename__ = "chatbot_analytics_settings"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", unique=True)

    enable_analytics: bool = Field(default=True)
    store_conversations: bool = Field(default=True)
    anonymize_user_data: bool = Field(default=False)
    retention_days: Optional[int] = None

    chatbot: Optional[Chatbot] = Relationship(back_populates="analytics_settings")  # type: ignore