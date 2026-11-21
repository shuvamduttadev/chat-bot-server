from datetime import datetime
from uuid import UUID

from sqlalchemy import ARRAY, DateTime, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Chatbot(Base):
    __tablename__ = "chatbots"
    __table_args__ = {"info": {"skip_autogenerate": True}}

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    agent_name: Mapped[str] = mapped_column("agent_name", String(100), nullable=False)
    agent_avatar: Mapped[str | None] = mapped_column("agent_avatar", Text, nullable=True)
    welcome_message: Mapped[str | None] = mapped_column("welcome_message", Text, nullable=True)
    instructions: Mapped[str] = mapped_column("instructions", Text, nullable=False)
    allowed_domains: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=True, default=list)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
