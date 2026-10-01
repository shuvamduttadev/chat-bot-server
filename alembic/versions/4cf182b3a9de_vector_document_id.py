"""Rename vector identifier for OpenSearch Serverless.

Revision ID: 4cf182b3a9de
Revises: d5b6af494acf
"""

from alembic import op

revision = "4cf182b3a9de"
down_revision = "d5b6af494acf"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("ix_chatbot_file_chunks_qdrant_point_id", table_name="chatbot_file_chunks")
    with op.batch_alter_table("chatbot_file_chunks") as batch:
        batch.alter_column("qdrant_point_id", new_column_name="vector_document_id")
    op.create_index(
        "ix_chatbot_file_chunks_vector_document_id", "chatbot_file_chunks", ["vector_document_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_chatbot_file_chunks_vector_document_id", table_name="chatbot_file_chunks")
    with op.batch_alter_table("chatbot_file_chunks") as batch:
        batch.alter_column("vector_document_id", new_column_name="qdrant_point_id")
    op.create_index(
        "ix_chatbot_file_chunks_qdrant_point_id", "chatbot_file_chunks", ["qdrant_point_id"]
    )
