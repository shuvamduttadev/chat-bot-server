import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import SQLModel, Field, Column


class ChatbotFileChunk(SQLModel, table=True):
    __tablename__ = "chatbot_file_chunks"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", index=True)
    file_id: uuid.UUID = Field(foreign_key="chatbot_files.id", index=True)

    chunk_index: int = Field(nullable=False, index=True)
    chunk_text: str = Field(nullable=False)
    token_count: int = Field(default=0, nullable=False)

    embedding_model: Optional[str] = Field(default=None)
    qdrant_point_id: Optional[str] = Field(default=None, index=True)
    chunk_metadata: Optional[dict[str, Any]] = Field(
        default=None,
        sa_column=Column("metadata", JSONB),
    )

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
