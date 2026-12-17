"""Track when each refresh family last proved a second factor

Step-up enforcement: the access tokens minted from a family carry ``mfa_at``
from this column, and sensitive mutations require it to be recent.

Revision ID: d6e7f8a9b0c1
Revises: a9b8c7d6e5f4
Create Date: 2026-12-17
"""

import sqlalchemy as sa
from alembic import op

revision = "d6e7f8a9b0c1"
down_revision = "a9b8c7d6e5f4"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "refresh_tokens",
        sa.Column("mfa_verified_at", sa.DateTime(), nullable=True),
    )


def downgrade():
    op.drop_column("refresh_tokens", "mfa_verified_at")
