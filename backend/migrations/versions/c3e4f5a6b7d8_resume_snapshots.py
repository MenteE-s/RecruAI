"""Resume snapshots (CV optimization)

Saved versions of the structured resume, re-exportable as PDF.

Revision ID: c3e4f5a6b7d8
Revises: b2d3e4f5a6c7
Create Date: 2026-12-20
"""

import sqlalchemy as sa
from alembic import op

revision = "c3e4f5a6b7d8"
down_revision = "b2d3e4f5a6c7"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "resume_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=True),
        sa.Column("template", sa.String(length=30), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
    )
    op.create_index(
        "ix_resume_snapshots_user_id", "resume_snapshots", ["user_id"]
    )


def downgrade():
    op.drop_index("ix_resume_snapshots_user_id", table_name="resume_snapshots")
    op.drop_table("resume_snapshots")
