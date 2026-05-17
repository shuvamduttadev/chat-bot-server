"""chatbot widget user links table

Revision ID: e9f0b2c4d1a8
Revises: c47749f71d5d
Create Date: 2026-05-17 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e9f0b2c4d1a8'
down_revision: Union[str, Sequence[str], None] = 'c47749f71d5d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'chatbot_widget_user_links',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('widget_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('chatbot_id', sa.Uuid(), nullable=False),
        sa.Column('linked_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('unlinked_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['widget_id'], ['chatbot_widgets.id'], name=op.f('chatbot_widget_user_links_widget_id_fkey')),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('chatbot_widget_user_links_user_id_fkey')),
        sa.ForeignKeyConstraint(['chatbot_id'], ['chatbots.id'], name=op.f('chatbot_widget_user_links_chatbot_id_fkey')),
        sa.PrimaryKeyConstraint('id', name=op.f('chatbot_widget_user_links_pkey')),
    )
    op.create_index(op.f('ix_chatbot_widget_user_links_widget_id'), 'chatbot_widget_user_links', ['widget_id'], unique=False)
    op.create_index(op.f('ix_chatbot_widget_user_links_user_id'), 'chatbot_widget_user_links', ['user_id'], unique=False)
    op.create_index(op.f('ix_chatbot_widget_user_links_chatbot_id'), 'chatbot_widget_user_links', ['chatbot_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_chatbot_widget_user_links_chatbot_id'), table_name='chatbot_widget_user_links')
    op.drop_index(op.f('ix_chatbot_widget_user_links_user_id'), table_name='chatbot_widget_user_links')
    op.drop_index(op.f('ix_chatbot_widget_user_links_widget_id'), table_name='chatbot_widget_user_links')
    op.drop_table('chatbot_widget_user_links')
