"""widget token registry table

Revision ID: f2a1c5d8e3b9
Revises: e9f0b2c4d1a8
Create Date: 2026-05-17 18:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f2a1c5d8e3b9'
down_revision: Union[str, Sequence[str], None] = 'e9f0b2c4d1a8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'chatbot_widget_token_registry',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('widget_id', sa.Uuid(), nullable=False),
        sa.Column('token_jti', sa.String(length=64), nullable=False),
        sa.Column('issued_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('revoked', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['widget_id'], ['chatbot_widgets.id'], name=op.f('chatbot_widget_token_registry_widget_id_fkey')),
        sa.PrimaryKeyConstraint('id', name=op.f('chatbot_widget_token_registry_pkey')),
        sa.UniqueConstraint('token_jti', name=op.f('chatbot_widget_token_registry_token_jti_key')),
    )
    op.create_index(op.f('ix_chatbot_widget_token_registry_widget_id'), 'chatbot_widget_token_registry', ['widget_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_chatbot_widget_token_registry_widget_id'), table_name='chatbot_widget_token_registry')
    op.drop_table('chatbot_widget_token_registry')
