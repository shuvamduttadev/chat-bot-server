import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlmodel import SQLModel, Field


class IngestionJob(SQLModel, table=True):
    __tablename__ = "ingestion_jobs"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chatbot_id: uuid.UUID = Field(foreign_key="chatbots.id", index=True)
    file_id: uuid.UUID = Field(foreign_key="chatbot_files.id", index=True)

    job_type: str = Field(nullable=False, index=True)
    status: str = Field(default="queued", index=True)  # queued|processing|completed|failed
    retry_count: int = Field(default=0, nullable=False)

    started_at: Optional[datetime] = Field(default=None)
    completed_at: Optional[datetime] = Field(default=None)
    worker_id: Optional[str] = Field(default=None, index=True)
    error_message: Optional[str] = Field(default=None)

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

