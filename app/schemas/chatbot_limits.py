import uuid
from datetime import datetime, timezone
from typing import Dict, Optional, TYPE_CHECKING
from sqlmodel import Column, SQLModel, Field, Relationship, JSON, String

if TYPE_CHECKING:
    from app.schemas.chatbot import Chatbot

class ChatbotLimits(SQLModel, table=True):
    __tablename__ = "chatbot_limits"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", unique=True)

    is_unlimited: bool = Field(default=False)

    monthly_message_limit: Optional[int] = Field(default=1000, description="Max messages allowed per billing cycle")
    monthly_token_limit: Optional[int] = Field(default=None, description="Max AI tokens allowed per billing cycle")

    max_token: Optional[int] = None
    rate_limit_per_minute: Optional[int] = None
    rate_limit_strategy: str = Field(
        default="ip", 
        sa_column=Column(String(20), server_default="ip"), 
        description="Limit identifier strategy: 'ip', 'session', or 'user'"
    )

    max_file_size_mb: int = Field(default=5, description="Max file upload size in MB")
    max_files_per_message: int = Field(default=3, description="Max attachment uploads per user message")

    chatbot: Optional["Chatbot"] = Relationship(back_populates="limits")  # type: ignore

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column_kwargs={"onupdate": lambda: datetime.now(timezone.utc)}
    )