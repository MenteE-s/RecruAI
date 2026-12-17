"""Remove visitor-identifying data already stored in profile_analytics

FR-08 from docs/SECURITY_PERFORMANCE_REVIEW.md. New rows are anonymized at
write time; this cleans up what the old code stored: raw IP, user agent,
session id, and full referrer URLs (which can carry search terms).

Revision ID: f1e2d3c4b5a6
Revises: e9f0a1b2c3d4
Create Date: 2026-12-15
"""

from alembic import op

revision = "f1e2d3c4b5a6"
down_revision = "e9f0a1b2c3d4"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "UPDATE profile_analytics SET "
        "referrer = substring(referrer from '^(https?://[^/]+)'), "
        "ip_address = NULL, user_agent = NULL, session_id = NULL"
    )


def downgrade():
    # Deliberately irreversible: the raw visitor data was destroyed because it
    # should not have been retained. There is nothing to restore.
    pass
