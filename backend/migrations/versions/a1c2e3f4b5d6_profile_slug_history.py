"""Retired public profile handles (P6 slug lifecycle)

Old /in/<slug> links keep resolving after a handle change, and a retired slug
can never be claimed by another account.

Revision ID: a1c2e3f4b5d6
Revises: d6e7f8a9b0c1
Create Date: 2026-12-19
"""

import sqlalchemy as sa
from alembic import op

revision = "a1c2e3f4b5d6"
down_revision = "d6e7f8a9b0c1"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "profile_slug_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("slug", sa.String(length=30), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("slug", name="uq_profile_slug_history_slug"),
    )
    op.create_index(
        "ix_profile_slug_history_user_id",
        "profile_slug_history",
        ["user_id"],
    )


def downgrade():
    op.drop_index("ix_profile_slug_history_user_id", table_name="profile_slug_history")
    op.drop_table("profile_slug_history")
