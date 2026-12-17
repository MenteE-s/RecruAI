"""Search indexes for scale: pg_trgm on ILIKE columns, GIN on posts FTS

FR-06 from docs/SECURITY_PERFORMANCE_REVIEW.md. At small row counts the
substring searches are invisible; at a million rows each one is a sequential
scan and each job search re-evaluates to_tsvector for every post.

OPERATIONS NOTE: `ADD COLUMN ... GENERATED ... STORED` rewrites `posts` under an
ACCESS EXCLUSIVE lock, and the GIN builds hold writes while they run. That is
fine at beta size; on a large table, schedule a window (or add the column and
build the indexes CONCURRENTLY outside the migration transaction).

Revision ID: e9f0a1b2c3d4
Revises: b7d9f1a3c5e8
Create Date: 2026-12-15
"""

from alembic import op

revision = "e9f0a1b2c3d4"
down_revision = "b7d9f1a3c5e8"
branch_labels = None
depends_on = None


# Keep in sync with Post.SEARCH_VECTOR_EXPRESSION in models/post.py. Duplicated
# on purpose: a migration must describe the schema at this point in history,
# even if the model expression changes later.
POSTS_SEARCH_VECTOR_EXPRESSION = (
    "setweight(to_tsvector('english', coalesce(title, '')), 'A') || "
    "setweight(to_tsvector('english', coalesce(requirements, '')), 'B') || "
    "setweight(to_tsvector('english', coalesce(description, '')), 'C') || "
    "setweight(to_tsvector('english', coalesce(category, '') || ' ' "
    "|| coalesce(location, '')), 'D')"
)

# Keep in sync with the Index declarations in models/user.py,
# models/organization.py and models/post.py.
TRIGRAM_INDEXES = (
    ("ix_users_name_trgm", "users", "name"),
    ("ix_users_headline_trgm", "users", "headline"),
    ("ix_users_current_position_trgm", "users", "current_position"),
    ("ix_users_current_company_trgm", "users", "current_company"),
    ("ix_users_location_trgm", "users", "location"),
    ("ix_organizations_name_trgm", "organizations", "name"),
    ("ix_organizations_industry_trgm", "organizations", "industry"),
    ("ix_organizations_location_trgm", "organizations", "location"),
    ("ix_posts_location_trgm", "posts", "location"),
)


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    op.execute(
        "ALTER TABLE posts ADD COLUMN search_vector tsvector "
        f"GENERATED ALWAYS AS ({POSTS_SEARCH_VECTOR_EXPRESSION}) STORED"
    )
    op.execute(
        "CREATE INDEX ix_posts_search_vector ON posts USING gin (search_vector)"
    )

    for name, table, column in TRIGRAM_INDEXES:
        op.execute(
            f"CREATE INDEX {name} ON {table} USING gin ({column} gin_trgm_ops)"
        )


def downgrade():
    for name, _table, _column in TRIGRAM_INDEXES:
        op.execute(f"DROP INDEX IF EXISTS {name}")
    op.execute("DROP INDEX IF EXISTS ix_posts_search_vector")
    op.execute("ALTER TABLE posts DROP COLUMN IF EXISTS search_vector")
    op.execute("DROP EXTENSION IF EXISTS pg_trgm")
