# app/models/chatbot.py
from __future__ import annotations
import uuid
from datetime import datetime, timezone
from typing import Optional, List, TYPE_CHECKING
from sqlmodel import SQLModel, Field, Relationship
from app.schemas.chatbot_ui_settings import ChatbotUISettings
from app.schemas.chatbot_behavior_settings import ChatbotBehaviorSettings   
from app.schemas.chatbot_window_settings import ChatbotWindowSettings
from app.schemas.chatbot_limits import ChatbotLimits
from app.schemas.chatbot_analytics_settings import ChatbotAnalyticsSettings
if TYPE_CHECKING:
    from app.schemas.user import User
class Chatbot(SQLModel, table=True):
    __tablename__ = "chatbots"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)

    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)

    name: str = Field(nullable=False)
    slug: str = Field(index=True, unique=True)

    api_key: str = Field(index=True, unique=True)

    status: str = Field(default="active")  # active / disabled / archived

    welcome_message: Optional[str] = None
    tooltip_text: Optional[str] = None
    input_placeholder: Optional[str] = None

    model_name: Optional[str] = Field(default=None)
    model_provider: Optional[str] = Field(default=None)
    temperature: float = Field(default=0.7)
    top_p: float = Field(default=1.0)
    max_tokens: int = Field(default=1000)

    config_version: int = Field(default=1)

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    deleted_at: Optional[datetime] = None

    # Relationships
    owner: Optional[User] = Relationship(back_populates="chatbots")  # type: ignore
    ui_settings: Optional[ChatbotUISettings] = Relationship(back_populates="chatbot")
    behavior_settings: Optional[ChatbotBehaviorSettings] = Relationship(back_populates="chatbot")
    window_settings: Optional[ChatbotWindowSettings] = Relationship(back_populates="chatbot")
    limits: Optional[ChatbotLimits] = Relationship(back_populates="chatbot")
    analytics_settings: Optional[ChatbotAnalyticsSettings] = Relationship(back_populates="chatbot")