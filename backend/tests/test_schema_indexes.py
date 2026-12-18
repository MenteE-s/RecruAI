"""Schema contracts for the high-volume auth and invitation paths."""

from sqlalchemy import text

from backend.extensions import db


def _indexes():
    rows = db.session.execute(
        text(
            "SELECT indexname, indexdef FROM pg_indexes "
            "WHERE schemaname = current_schema()"
        )
    ).all()
    return {name: definition for name, definition in rows}


def test_password_reset_lookup_has_a_composite_index():
    indexes = _indexes()
    definition = indexes["ix_email_otps_user_purpose_created"]

    assert "user_id" in definition
    assert "purpose" in definition
    assert "created_at" in definition


def test_case_insensitive_user_lookup_is_indexed():
    definition = _indexes()["ix_users_email_lower"]

    assert "lower" in definition.lower()
    assert "email" in definition


def test_invitation_resend_lookup_is_indexed():
    definition = _indexes()["ix_org_invitations_org_email_lower"]

    assert "organization_id" in definition
    assert "lower" in definition.lower()
    assert "email" in definition


def test_search_trigram_and_fts_indexes_exist():
    """FR-06: substring search and job FTS must not be sequential scans."""
    indexes = _indexes()

    for name in (
        "ix_users_name_trgm",
        "ix_users_headline_trgm",
        "ix_users_current_position_trgm",
        "ix_users_current_company_trgm",
        "ix_users_location_trgm",
        "ix_organizations_name_trgm",
        "ix_organizations_industry_trgm",
        "ix_organizations_location_trgm",
        "ix_posts_location_trgm",
    ):
        assert name in indexes, f"missing trigram index {name}"
        assert "gin" in indexes[name].lower()

    assert "ix_posts_search_vector" in indexes
    assert "gin" in indexes["ix_posts_search_vector"].lower()


def test_post_search_vector_is_a_stored_generated_column(make_org):
    from backend.models import Post

    generated = db.session.execute(
        text(
            "SELECT is_generated FROM information_schema.columns "
            "WHERE table_name = 'posts' AND column_name = 'search_vector'"
        )
    ).scalar()
    assert generated == "ALWAYS"

    org = make_org()
    post = Post(organization_id=org.id, title="Kubernetes Engineer", status="active")
    db.session.add(post)
    db.session.commit()

    vector = db.session.execute(
        text("SELECT search_vector::text FROM posts WHERE id = :id"), {"id": post.id}
    ).scalar()
    # English stemming: "Kubernetes" is stored as the lexeme "kubernet".
    assert "kubernet" in vector


def test_token_lookups_remain_unique():
    indexes = _indexes()

    for table in ("refresh_tokens", "organization_invitations"):
        definitions = [
            definition
            for definition in indexes.values()
            if table in definition
        ]
        assert any(
            "token_hash" in definition and "unique" in definition.lower()
            for definition in definitions
        ), f"{table} lost its unique token_hash index"
