"""chatbot files and ingestion tables

Revision ID: 3b7c3e7ac2f4
Revises: a10c53ca5bc8
Create Date: 2026-05-24

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

try:
    from sqlalchemy.dialects import postgresql
except Exception:  # pragma: no cover
    postgresql = None  # type: ignore


# revision identifiers, used by Alembic.
revision: str = "3b7c3e7ac2f4"
down_revision: Union[str, Sequence[str], None] = "a10c53ca5bc8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _uuid_col() -> sa.types.TypeEngine:
    bind = op.get_bind()
    if postgresql is not None and bind.dialect.name == "postgresql":
        return postgresql.UUID(as_uuid=True)
    return sa.Uuid()  # Match SQLAlchemy UUID storage on SQLite (32 hex characters).


def _jsonb_col() -> sa.types.TypeEngine:
    bind = op.get_bind()
    if postgresql is not None and bind.dialect.name == "postgresql":
        return postgresql.JSONB
    return sa.JSON


def _create_index(name: str, table: str, columns: list[str]) -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        cols = ", ".join(columns)
        op.execute(sa.text(f"CREATE INDEX IF NOT EXISTS {name} ON {table} ({cols})"))
        return
    op.create_index(name, table, columns)


def upgrade() -> None:
    uuid_t = _uuid_col()
    json_t = _jsonb_col()

    op.create_table(
        "chatbot_files",
        sa.Column("id", uuid_t, primary_key=True, nullable=False),
        sa.Column("chatbot_id", uuid_t, sa.ForeignKey("chatbots.id"), nullable=False),
        sa.Column("file_name", sa.String(), nullable=False),
        sa.Column("original_file_name", sa.String(), nullable=False),
        sa.Column("s3_key", sa.String(), nullable=False),
        sa.Column("s3_url", sa.String(), nullable=False),
        sa.Column("mime_type", sa.String(), nullable=False),
        sa.Column("file_extension", sa.String(), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(), nullable=False),
        sa.Column("embedding_model", sa.String(), nullable=True),
        sa.Column("total_pages", sa.Integer(), nullable=True),
        sa.Column("total_chunks", sa.Integer(), nullable=True),
        sa.Column("total_tokens", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(), nullable=False, server_default="queued"),
        sa.Column("processing_error", sa.Text(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    _create_index("ix_chatbot_files_chatbot_id", "chatbot_files", ["chatbot_id"])
    _create_index("ix_chatbot_files_s3_key", "chatbot_files", ["s3_key"])
    _create_index("ix_chatbot_files_file_extension", "chatbot_files", ["file_extension"])
    _create_index("ix_chatbot_files_content_hash", "chatbot_files", ["content_hash"])
    _create_index("ix_chatbot_files_status", "chatbot_files", ["status"])

    op.create_table(
        "chatbot_file_chunks",
        sa.Column("id", uuid_t, primary_key=True, nullable=False),
        sa.Column("chatbot_id", uuid_t, sa.ForeignKey("chatbots.id"), nullable=False),
        sa.Column("file_id", uuid_t, sa.ForeignKey("chatbot_files.id"), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("chunk_text", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("embedding_model", sa.String(), nullable=True),
        sa.Column("qdrant_point_id", sa.String(), nullable=True),
        sa.Column("metadata", json_t, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    _create_index("ix_chatbot_file_chunks_chatbot_id", "chatbot_file_chunks", ["chatbot_id"])
    _create_index("ix_chatbot_file_chunks_file_id", "chatbot_file_chunks", ["file_id"])
    _create_index("ix_chatbot_file_chunks_chunk_index", "chatbot_file_chunks", ["chunk_index"])
    _create_index("ix_chatbot_file_chunks_qdrant_point_id", "chatbot_file_chunks", ["qdrant_point_id"])

    op.create_table(
        "ingestion_jobs",
        sa.Column("id", uuid_t, primary_key=True, nullable=False),
        sa.Column("chatbot_id", uuid_t, sa.ForeignKey("chatbots.id"), nullable=False),
        sa.Column("file_id", uuid_t, sa.ForeignKey("chatbot_files.id"), nullable=False),
        sa.Column("job_type", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False, server_default="queued"),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("worker_id", sa.String(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    _create_index("ix_ingestion_jobs_chatbot_id", "ingestion_jobs", ["chatbot_id"])
    _create_index("ix_ingestion_jobs_file_id", "ingestion_jobs", ["file_id"])
    _create_index("ix_ingestion_jobs_job_type", "ingestion_jobs", ["job_type"])
    _create_index("ix_ingestion_jobs_status", "ingestion_jobs", ["status"])
    _create_index("ix_ingestion_jobs_worker_id", "ingestion_jobs", ["worker_id"])


def downgrade() -> None:
    op.drop_index("ix_ingestion_jobs_worker_id", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_status", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_job_type", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_file_id", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_chatbot_id", table_name="ingestion_jobs")
    op.drop_table("ingestion_jobs")

    op.drop_index("ix_chatbot_file_chunks_qdrant_point_id", table_name="chatbot_file_chunks")
    op.drop_index("ix_chatbot_file_chunks_chunk_index", table_name="chatbot_file_chunks")
    op.drop_index("ix_chatbot_file_chunks_file_id", table_name="chatbot_file_chunks")
    op.drop_index("ix_chatbot_file_chunks_chatbot_id", table_name="chatbot_file_chunks")
    op.drop_table("chatbot_file_chunks")

    op.drop_index("ix_chatbot_files_status", table_name="chatbot_files")
    op.drop_index("ix_chatbot_files_content_hash", table_name="chatbot_files")
    op.drop_index("ix_chatbot_files_file_extension", table_name="chatbot_files")
    op.drop_index("ix_chatbot_files_s3_key", table_name="chatbot_files")
    op.drop_index("ix_chatbot_files_chatbot_id", table_name="chatbot_files")
    op.drop_table("chatbot_files")
