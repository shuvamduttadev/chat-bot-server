import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlmodel import SQLModel, Field

if TYPE_CHECKING:
    from app.schemas.chatbot_widget import ChatbotWidget


class WidgetTokenRegistry(SQLModel, table=True):
    __tablename__ = "chatbot_widget_token_registry"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    widget_id: uuid.UUID = Field(foreign_key="chatbot_widgets.id", index=True, nullable=False)
    token_jti: str = Field(unique=True, max_length=64, nullable=False)

    issued_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: datetime = Field(nullable=False)
    revoked: bool = Field(default=False)
    revoked_at: Optional[datetime] = None
