from __future__ import annotations
import uuid
from datetime import datetime, timezone
from typing import Optional, List, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship

if TYPE_CHECKING:
    from app.schemas.chatbot import Chatbot

class ChatbotWindowSettings(SQLModel, table=True):
    __tablename__ = "chatbot_window_settings"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", unique=True)

    auto_open_mode: str = Field(default="disabled")  
    # disabled / instant / delayed

    auto_open_delay_seconds: Optional[int] = None
    default_open_state: bool = Field(default=False)

    thinking_message: Optional[str] = Field(default="Hang in there! I'm thinking...")
    provider_error_message: Optional[str] = None
    moderation_block_message: Optional[str] = None

    chatbot: Optional[Chatbot] = Relationship(back_populates="window_settings")  # type: ignore