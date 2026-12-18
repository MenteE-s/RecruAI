"""FR-05: stored URL fields must only ever hold http(s) URLs."""

from backend.extensions import db
from backend.models import SocialMediaLink, User
from backend.utils.security import sanitize_url


def test_sanitize_url_accepts_http_and_https():
    assert sanitize_url("https://example.com/a?b=1") == "https://example.com/a?b=1"
    assert sanitize_url("http://example.com") == "http://example.com"


def test_sanitize_url_upgrades_a_bare_domain():
    assert sanitize_url("example.com") == "https://example.com"
    assert sanitize_url("  linkedin.com/in/sania  ") == "https://linkedin.com/in/sania"


def test_sanitize_url_rejects_dangerous_or_empty_values():
    for bad in (
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "file:///etc/passwd",
        "mailto:a@b.c",
        "",
        None,
    ):
        assert sanitize_url(bad) is None


def test_profile_update_rejects_a_non_http_url(client, make_user, auth_headers):
    user = make_user()

    response = client.put(
        "/api/auth/me",
        json={"website": "javascript:alert(1)"},
        headers=auth_headers(user),
    )

    assert response.status_code == 400
    db.session.expire_all()
    assert db.session.get(User, user.id).website is None


def test_profile_update_normalizes_a_bare_domain(client, make_user, auth_headers):
    user = make_user()

    response = client.put(
        "/api/auth/me",
        json={"website": "example.com"},
        headers=auth_headers(user),
    )

    assert response.status_code == 200
    db.session.expire_all()
    assert db.session.get(User, user.id).website == "https://example.com"


def test_social_link_rejects_a_non_http_url(client, make_user, auth_headers):
    user = make_user()

    response = client.post(
        "/api/profile/social-media-links",
        json={"platform": "GitHub", "url": "javascript:alert(1)"},
        headers=auth_headers(user),
    )

    assert response.status_code == 400
    assert SocialMediaLink.query.filter_by(user_id=user.id).count() == 0


def test_social_link_creation_returns_201(client, make_user, auth_headers):
    user = make_user()

    response = client.post(
        "/api/profile/social-media-links",
        json={"platform": "GitHub", "url": "github.com/sania040"},
        headers=auth_headers(user),
    )

    assert response.status_code == 201
    link = SocialMediaLink.query.filter_by(user_id=user.id).one()
    assert link.url == "https://github.com/sania040"
