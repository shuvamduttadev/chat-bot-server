from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import conv

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.agent_conversation import AgentConversation
    from app.models.agent_widget import AgentWidget


class AgentSession(Base):
    __tablename__ = "agent_session"
    __table_args__ = (
        ForeignKeyConstraint(
            ("widget_id", "chatbot_id"),
            ("agent_widget.id", "agent_widget.chatbot_id"),
            ondelete="CASCADE",
        ),
        UniqueConstraint("id", "chatbot_id", name="uq_agent_session_id_chatbot_id"),
        CheckConstraint(
            "status IN ('active', 'closed', 'expired')",
            name=conv("ck_agent_session_status"),
        ),
        Index("idx_agent_session_widget_status", "widget_id", "status"),
        Index("idx_agent_session_chatbot_created", "chatbot_id", "created_at"),
        Index("idx_agent_session_expires_at", "expires_at"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    widget_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    chatbot_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active", server_default=text("'active'")
    )
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    meta: Mapped[dict[str, object]] = mapped_column(
        "metadata", JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    widget: Mapped["AgentWidget"] = relationship(
        "AgentWidget", back_populates="sessions", lazy="raise"
    )
    
    messages: Mapped[list["AgentConversation"]] = relationship(
        "AgentConversation",
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="raise",
    )