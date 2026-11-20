from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.agent_session import AgentSession


class AgentWidget(Base):
    __tablename__ = "agent_widget"
    __table_args__ = (
        UniqueConstraint("id", "chatbot_id", name="uq_agent_widget_id_chatbot_id"),
        Index("idx_agent_widget_chatbot_id", "chatbot_id"),
        Index("idx_agent_widget_chatbot_last_seen", "chatbot_id", "last_seen_at"),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    chatbot_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("chatbots.id", ondelete="CASCADE"), nullable=False
    )
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    meta: Mapped[dict[str, object]] = mapped_column(
        "metadata", JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    sessions: Mapped[list["AgentSession"]] = relationship(
        "AgentSession",
        back_populates="widget",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="raise",
    )