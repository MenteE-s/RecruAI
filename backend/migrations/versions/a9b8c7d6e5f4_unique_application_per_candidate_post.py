"""One application per candidate per job

AP3: the route checked existence in Python, which two concurrent submits can
both pass. Deduplicate what is already stored (keeping the earliest row),
repoint notifications at the survivor, then enforce with a unique constraint.

Revision ID: a9b8c7d6e5f4
Revises: b2c3d4e5f6a7
Create Date: 2026-12-16
"""

from alembic import op

revision = "a9b8c7d6e5f4"
down_revision = "b2c3d4e5f6a7"
branch_labels = None
depends_on = None


def upgrade():
    # 1. Notifications that point at a doomed duplicate follow the survivor.
    op.execute(
        """
        WITH ranked AS (
            SELECT id,
                   first_value(id) OVER (
                       PARTITION BY user_id, post_id ORDER BY id
                   ) AS keep_id,
                   row_number() OVER (
                       PARTITION BY user_id, post_id ORDER BY id
                   ) AS rn
              FROM applications
        )
        UPDATE notifications n
           SET related_application_id = ranked.keep_id
          FROM ranked
         WHERE n.related_application_id = ranked.id
           AND ranked.rn > 1
        """
    )
    # 2. Stage history of duplicates is removed explicitly (do not rely on the
    #    FK's cascade having been created with the right option everywhere).
    op.execute(
        """
        WITH ranked AS (
            SELECT id,
                   row_number() OVER (
                       PARTITION BY user_id, post_id ORDER BY id
                   ) AS rn
              FROM applications
        )
        DELETE FROM application_stage_history h
         USING ranked
         WHERE h.application_id = ranked.id
           AND ranked.rn > 1
        """
    )
    # 3. Drop the duplicate applications themselves.
    op.execute(
        """
        WITH ranked AS (
            SELECT id,
                   row_number() OVER (
                       PARTITION BY user_id, post_id ORDER BY id
                   ) AS rn
              FROM applications
        )
        DELETE FROM applications a
         USING ranked
         WHERE a.id = ranked.id
           AND ranked.rn > 1
        """
    )
    # 4. Enforce it from now on.
    op.execute(
        "ALTER TABLE applications "
        "ADD CONSTRAINT uq_applications_user_post UNIQUE (user_id, post_id)"
    )


def downgrade():
    op.execute(
        "ALTER TABLE applications DROP CONSTRAINT IF EXISTS uq_applications_user_post"
    )
