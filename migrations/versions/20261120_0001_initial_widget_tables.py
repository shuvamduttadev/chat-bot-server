"""Create widget mount tables

Revision ID: 20261120_0001
Revises:
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20261120_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agent_widget",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("chatbot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("first_parent_origin", sa.String(length=255), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["chatbot_id"], ["chatbots.id"], name="fk_agent_widget_chatbot_id_chatbots", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_agent_widget"),
        sa.UniqueConstraint("id", "chatbot_id", name="uq_agent_widget_id_chatbot_id"),
    )
    op.create_index("idx_agent_widget_chatbot_id", "agent_widget", ["chatbot_id"])
    op.create_index("idx_agent_widget_chatbot_last_seen", "agent_widget", ["chatbot_id", "last_seen_at"])

    op.create_table(
        "agent_session",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("widget_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chatbot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=20), server_default=sa.text("'active'"), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("status IN ('active', 'closed', 'expired')", name="ck_agent_session_status"),
        sa.ForeignKeyConstraint(
            ["widget_id", "chatbot_id"],
            ["agent_widget.id", "agent_widget.chatbot_id"],
            name="fk_agent_session_widget_id_agent_widget",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_agent_session"),
        sa.UniqueConstraint("id", "chatbot_id", name="uq_agent_session_id_chatbot_id"),
    )
    op.create_index("idx_agent_session_widget_status", "agent_session", ["widget_id", "status"])
    op.create_index("idx_agent_session_chatbot_created", "agent_session", ["chatbot_id", "created_at"])
    op.create_index("idx_agent_session_expires_at", "agent_session", ["expires_at"])

    op.create_table(
        "agent_conversation",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chatbot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("seq", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("sources", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("model", sa.String(length=100), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("role IN ('user', 'assistant', 'system', 'tool')", name="ck_agent_conversation_role"),
        sa.ForeignKeyConstraint(
            ["session_id", "chatbot_id"],
            ["agent_session.id", "agent_session.chatbot_id"],
            name="fk_agent_conversation_session_id_agent_session",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_agent_conversation"),
    )
    op.create_index("idx_agent_conversation_session_seq", "agent_conversation", ["session_id", "seq"])
    op.create_index("idx_agent_conversation_chatbot_created", "agent_conversation", ["chatbot_id", "created_at"])


def downgrade() -> None:
    op.drop_table("agent_conversation")
    op.drop_table("agent_session")
    op.drop_table("agent_widget")
