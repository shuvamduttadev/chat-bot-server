import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlmodel import SQLModel, Field

if TYPE_CHECKING:
    from app.schemas.chatbot import Chatbot
    from app.schemas.chatbot_widget import ChatbotWidget
    from app.schemas.user import User


class ChatbotWidgetUserLink(SQLModel, table=True):
    __tablename__ = "chatbot_widget_user_links"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    widget_id: uuid.UUID = Field(foreign_key="chatbot_widgets.id", index=True, nullable=False)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True, nullable=False)
    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", index=True, nullable=False)

    linked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    unlinked_at: Optional[datetime] = None
