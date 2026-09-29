"""Index ordered conversation history and active file listings.

Revision ID: 6c92f130a801
Revises: 3b7c3e7ac2f4
"""
from alembic import op

revision = "6c92f130a801"
down_revision = "3b7c3e7ac2f4"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_messages_conversation_created", "chatbot_messages", ["conversation_id", "created_at", "id"])
    op.create_index("ix_files_chatbot_deleted_created", "chatbot_files", ["chatbot_id", "deleted_at", "created_at"])


def downgrade():
    op.drop_index("ix_files_chatbot_deleted_created", table_name="chatbot_files")
    op.drop_index("ix_messages_conversation_created", table_name="chatbot_messages")
