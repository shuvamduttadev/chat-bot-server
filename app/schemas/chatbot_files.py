import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlmodel import SQLModel, Field


class ChatbotFile(SQLModel, table=True):
    __tablename__ = "chatbot_files"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", index=True)

    file_name: str = Field(nullable=False)
    original_file_name: str = Field(nullable=False)
    s3_key: str = Field(nullable=False, index=True)
    s3_url: str = Field(nullable=False)
    mime_type: str = Field(nullable=False)
    file_extension: str = Field(nullable=False, index=True)
    file_size: int = Field(nullable=False)
    content_hash: str = Field(nullable=False, index=True)

    embedding_model: Optional[str] = Field(default=None)
    total_pages: Optional[int] = Field(default=None)
    total_chunks: Optional[int] = Field(default=None)
    total_tokens: Optional[int] = Field(default=None)

    status: str = Field(default="queued", index=True)  # queued|processing|completed|failed|deleted
    processing_error: Optional[str] = Field(default=None)
    processed_at: Optional[datetime] = Field(default=None)

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column_kwargs={"onupdate": lambda: datetime.now(timezone.utc)},
    )
    deleted_at: Optional[datetime] = Field(default=None)

