"""Embedding refresh queue (J5)

Profile and job changes enqueue a row; the scheduler worker re-embeds it in
the background instead of calling the provider inline on every save.

Revision ID: b2d3e4f5a6c7
Revises: a1c2e3f4b5d6
Create Date: 2026-12-19
"""

import sqlalchemy as sa
from alembic import op

revision = "b2d3e4f5a6c7"
down_revision = "a1c2e3f4b5d6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "embedding_refresh_queue",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("entity_type", sa.String(length=20), nullable=False),
        sa.Column("entity_id", sa.String(length=255), nullable=False),
        sa.Column("organization_id", sa.String(length=255), nullable=True),
        sa.Column("reason", sa.String(length=64), nullable=True),
        sa.Column("requested_at", sa.DateTime(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_embedding_refresh_entity",
        "embedding_refresh_queue",
        ["entity_type", "entity_id"],
    )
    op.create_index(
        "ix_embedding_refresh_due",
        "embedding_refresh_queue",
        ["next_attempt_at", "attempts"],
    )


def downgrade():
    op.drop_index("ix_embedding_refresh_due", table_name="embedding_refresh_queue")
    op.drop_index("ix_embedding_refresh_entity", table_name="embedding_refresh_queue")
    op.drop_table("embedding_refresh_queue")
