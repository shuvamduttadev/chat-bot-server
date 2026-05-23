import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING
from sqlalchemy.orm import Mapped
from sqlmodel import Column, SQLModel, Field, Relationship, JSON
from app.schemas.chatbot_ui_settings import ChatbotUISettings
from app.schemas.chatbot_behavior_settings import ChatbotBehaviorSettings   
from app.schemas.chatbot_limits import ChatbotLimits
from app.schemas.chatbot_analytics_settings import ChatbotAnalyticsSettings
if TYPE_CHECKING:
    from app.schemas.user import User
class Chatbot(SQLModel, table=True):
    __tablename__ = "chatbots"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    name: str = Field(nullable=False)
    api_key: str = Field(index=True, unique=True)
    status: str = Field(default="active")  # active / disabled / archived

    model_provider: Optional[str] = Field(default=None)
    model_name: Optional[str] = Field(default=None)
    model_region: Optional[str] = Field(default=None)
    config_version: int = Field(default=1)

    auth_model: str = Field(default="none")  # "none" | 'otp' | 'api'
    auth_api_url: Optional[str] = Field(default=None)  # For "api" auth_model, the URL to validate API keys

    allowed_origins: Optional[str] = Field(default=None) # Comma-separated list of allowed CORS origins

    response_source: str = Field(default="own_content")  # own_content / openai / hybrid

    dynamic_user_fields: Optional[dict] = Field(default=None, sa_column=Column(JSON))

    # env: Optional[str] = Field(default="development")

    # assistent_type: Optional[str] = Field(default="human")  # human / ai / both

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column_kwargs={"onupdate": lambda: datetime.now(timezone.utc)}
    )
    deleted_at: Optional[datetime] = None

    # Relationships
    owner: Optional["User"] = Relationship(back_populates="chatbots")  # type: ignore
    ui_settings: Optional[ChatbotUISettings] = Relationship(back_populates="chatbot")
    behavior_settings: Optional[ChatbotBehaviorSettings] = Relationship(back_populates="chatbot")
    limits: Optional[ChatbotLimits] = Relationship(back_populates="chatbot")
    analytics_settings: Optional[ChatbotAnalyticsSettings] = Relationship(back_populates="chatbot")