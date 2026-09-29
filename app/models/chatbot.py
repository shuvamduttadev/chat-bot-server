import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.chatbot_analytics_settings import ChatbotAnalyticsSettings
from app.models.chatbot_behavior_settings import ChatbotBehaviorSettings
from app.models.chatbot_limits import ChatbotLimits
from app.models.chatbot_ui_settings import ChatbotUISettings

if TYPE_CHECKING:
    from app.models.user import User


class Chatbot(Base):
    __tablename__ = "chatbots"
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, primary_key=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(nullable=False)
    api_key: Mapped[str] = mapped_column(index=True, unique=True, nullable=False)
    status: Mapped[str] = mapped_column(default="active", nullable=False)
    model_provider: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    model_name: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    model_region: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    config_version: Mapped[int] = mapped_column(default=1, nullable=False)
    auth_model: Mapped[str] = mapped_column(default="none", nullable=False)
    auth_api_url: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    allowed_origins: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    response_source: Mapped[str] = mapped_column(default="own_content", nullable=False)
    dynamic_user_fields: Mapped[Optional[dict]] = mapped_column(JSON, default=None, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(default=None, nullable=True)
    owner: Mapped[Optional["User"]] = relationship(back_populates="chatbots")
    ui_settings: Mapped[Optional[ChatbotUISettings]] = relationship(back_populates="chatbot")
    behavior_settings: Mapped[Optional[ChatbotBehaviorSettings]] = relationship(
        back_populates="chatbot"
    )
    limits: Mapped[Optional[ChatbotLimits]] = relationship(back_populates="chatbot")
    analytics_settings: Mapped[Optional[ChatbotAnalyticsSettings]] = relationship(
        back_populates="chatbot"
    )
