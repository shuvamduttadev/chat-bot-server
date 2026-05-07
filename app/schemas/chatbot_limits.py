from __future__ import annotations
import uuid
from datetime import datetime, timezone
from typing import Dict, Optional, List, TYPE_CHECKING
from sqlmodel import Column, SQLModel, Field, Relationship, JSON

if TYPE_CHECKING:
    from app.schemas.chatbot import Chatbot

class ChatbotLimits(SQLModel, table=True):
    __tablename__ = "chatbot_limits"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", unique=True)

    monthly_message_limit: Optional[int] = None
    max_tokens_per_message: Optional[int] = None
    rate_limit_per_minute: Optional[int] = None

    allowed_domains: Optional[Dict] = Field(
        sa_column=Column(JSON)
    )

    chatbot: Optional[Chatbot] = Relationship(back_populates="limits")  # type: ignore