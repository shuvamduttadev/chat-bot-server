from datetime import datetime
from uuid import UUID
from typing import TYPE_CHECKING
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import conv

from app.core.constants import ALLOWED_CONVERSATION_ROLES
from app.db.base import Base
if TYPE_CHECKING:
    from app.models.agent_session import AgentSession

class AgentConversation(Base):
    __tablename__ = "agent_conversation"
    __table_args__ = (
        ForeignKeyConstraint(
            ("session_id", "chatbot_id"),
            ("agent_session.id", "agent_session.chatbot_id"),
            ondelete="CASCADE",
        ),
        CheckConstraint(
            f"role IN ({', '.join(repr(role) for role in ALLOWED_CONVERSATION_ROLES)})",
            name=conv("ck_agent_conversation_role"),
        ),
        Index("idx_agent_conversation_session_seq", "session_id", "seq"),
        Index("idx_agent_conversation_chatbot_created", "chatbot_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    session_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    chatbot_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    seq: Mapped[int] = mapped_column(BigInteger, Identity(always=True), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sources: Mapped[list[object] | None] = mapped_column(JSONB, nullable=True)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    meta: Mapped[dict[str, object]] = mapped_column("metadata", JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    session: Mapped["AgentSession"] = relationship(back_populates="messages", lazy="raise")
