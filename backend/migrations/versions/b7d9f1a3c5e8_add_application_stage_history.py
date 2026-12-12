"""Add application stage history (audit trail).

Revision ID: b7d9f1a3c5e8
Revises: f7a8b9c0d1e2
Create Date: 2026-12-12
"""

from alembic import op
import sqlalchemy as sa


revision = "b7d9f1a3c5e8"
down_revision = "f7a8b9c0d1e2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "application_stage_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("application_id", sa.Integer(), nullable=False),
        sa.Column("from_status", sa.String(length=20), nullable=True),
        sa.Column("to_status", sa.String(length=20), nullable=True),
        sa.Column("from_stage", sa.String(length=50), nullable=True),
        sa.Column("to_stage", sa.String(length=50), nullable=True),
        sa.Column("changed_by_user_id", sa.Integer(), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["application_id"], ["applications.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["changed_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_application_stage_history_application_id",
        "application_stage_history",
        ["application_id"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_application_stage_history_application_id",
        table_name="application_stage_history",
    )
    op.drop_table("application_stage_history")
