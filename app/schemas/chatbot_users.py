import uuid
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING
from sqlmodel import Column, SQLModel, Field, Relationship, JSON

if TYPE_CHECKING:
    from app.schemas.chatbot import Chatbot

class ChatbotUser(SQLModel, table=True):
    __tablename__ = "chatbot_users"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", index=True)
    email: str = Field(index=True, unique=True, nullable=False)
    dynamic_fields_data: Optional[dict] = Field(default=None, sa_column=Column(JSON))

    is_blocked: bool = Field(default=True)
    is_verified: bool = Field(default=False)
    opt:int = Field(default=0)
    expires_at: Optional[datetime] = None

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column_kwargs={"onupdate": lambda: datetime.now(timezone.utc)}
    )
    deleted_at: Optional[datetime] = None