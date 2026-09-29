import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ChatbotFile(Base):
    __table_args__ = (
        Index("ix_files_chatbot_deleted_created", "chatbot_id", "deleted_at", "created_at"),
    )
    __tablename__ = "chatbot_files"
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, primary_key=True, nullable=False)
    chatbot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chatbots.id"), index=True, nullable=False
    )
    file_name: Mapped[str] = mapped_column(nullable=False)
    original_file_name: Mapped[str] = mapped_column(nullable=False)
    s3_key: Mapped[str] = mapped_column(nullable=False, index=True)
    s3_url: Mapped[str] = mapped_column(nullable=False)
    mime_type: Mapped[str] = mapped_column(nullable=False)
    file_extension: Mapped[str] = mapped_column(nullable=False, index=True)
    file_size: Mapped[int] = mapped_column(nullable=False)
    content_hash: Mapped[str] = mapped_column(nullable=False, index=True)
    embedding_model: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    total_pages: Mapped[Optional[int]] = mapped_column(default=None, nullable=True)
    total_chunks: Mapped[Optional[int]] = mapped_column(default=None, nullable=True)
    total_tokens: Mapped[Optional[int]] = mapped_column(default=None, nullable=True)
    status: Mapped[str] = mapped_column(default="queued", index=True, nullable=False)
    processing_error: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    processed_at: Mapped[Optional[datetime]] = mapped_column(default=None, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(default=None, nullable=True)
