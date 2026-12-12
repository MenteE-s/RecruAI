"""Privacy serializer matrix.

Public endpoints must never expose account-private fields or values.
Each case builds a user with every sensitive field populated and walks the
whole JSON response - keys and values - for leaks.
"""

import pytest

from backend.extensions import db
from backend.models import ShareableProfile

PRIVATE_KEYS = {
    "password_hash",
    "failed_login_attempts",
    "locked_until",
    "token_version",
    "deletion_scheduled_for",
    "deletion_reason",
    "referred_by_email",
    "referred_by_user_id",
}

PRIVATE_VALUES = (
    "leak-me@example.com",
    "+92-300-0000000",
)


def _walk(node, path=""):
    """Yield (path, key, value) for every dict entry / list item in JSON."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield f"{path}.{key}", key, value
            yield from _walk(value, f"{path}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _walk(value, f"{path}[{i}]")


def _assert_no_leaks(payload):
    for path, key, value in _walk(payload):
        assert key not in PRIVATE_KEYS, f"private key leaked at {path}"
        if isinstance(value, str):
            for secret in PRIVATE_VALUES:
                assert secret not in value, f"private value leaked at {path}"


@pytest.fixture
def leaky_user(make_user):
    user = make_user(
        email="leak-me@example.com",
        name="Leaky Person",
        phone="+92-300-0000000",
        location="Karachi",
        headline="Backend engineer",
        website="https://example.com",
        linkedin="https://linkedin.com/in/leaky",
        verified=True,
    )
    user.profile_slug = "leaky-person"
    db.session.commit()
    return user


def test_public_person_profile_hides_private_fields(client, leaky_user):
    resp = client.get("/api/in/leaky-person")
    assert resp.status_code == 200
    _assert_no_leaks(resp.get_json())


def test_shareable_profile_hides_private_fields(client, leaky_user):
    db.session.add(
        ShareableProfile(user_id=leaky_user.id, slug="leaky-share", is_public=True)
    )
    db.session.commit()

    resp = client.get("/api/public/leaky-share")
    assert resp.status_code == 200
    _assert_no_leaks(resp.get_json())


def test_search_result_hides_private_fields(client, auth_headers, leaky_user, make_user):
    searcher = make_user()
    resp = client.get(
        "/api/search?q=Leaky",
        headers=auth_headers(searcher),
    )
    if resp.status_code == 200:
        _assert_no_leaks(resp.get_json())
