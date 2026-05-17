"""chatbot widgets table

Revision ID: c2a3b2f4c9aa
Revises: 98ca111c22c1
Create Date: 2026-05-17

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c2a3b2f4c9aa"
down_revision: Union[str, Sequence[str], None] = "98ca111c22c1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "chatbot_widgets",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("chatbot_id", sa.UUID(), nullable=False),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.String(), nullable=True),
        sa.Column("browser", sa.String(length=100), nullable=True),
        sa.Column("os", sa.String(length=100), nullable=True),
        sa.Column("region", sa.String(length=100), nullable=True),
        sa.Column("country", sa.String(length=10), nullable=True),
        sa.Column("is_blocked", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["chatbot_id"], ["chatbots.id"], name=op.f("chatbot_widgets_chatbot_id_fkey")),
        sa.PrimaryKeyConstraint("id", name=op.f("chatbot_widgets_pkey")),
    )
    op.create_index(op.f("ix_chatbot_widgets_chatbot_id"), "chatbot_widgets", ["chatbot_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_chatbot_widgets_chatbot_id"), table_name="chatbot_widgets")
    op.drop_table("chatbot_widgets")

