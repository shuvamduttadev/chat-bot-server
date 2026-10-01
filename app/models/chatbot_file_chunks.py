import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ChatbotFileChunk(Base):
    __tablename__ = "chatbot_file_chunks"
    id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, primary_key=True, nullable=False)
    chatbot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chatbots.id"), index=True, nullable=False
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chatbot_files.id"), index=True, nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(nullable=False, index=True)
    chunk_text: Mapped[str] = mapped_column(nullable=False)
    token_count: Mapped[int] = mapped_column(default=0, nullable=False)
    embedding_model: Mapped[Optional[str]] = mapped_column(default=None, nullable=True)
    vector_document_id: Mapped[Optional[str]] = mapped_column(
        default=None, index=True, nullable=True
    )
    chunk_metadata: Mapped[Optional[dict[str, Any]]] = mapped_column(
        "metadata", JSON().with_variant(JSONB(), "postgresql"), default=None, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc), nullable=False
    )
