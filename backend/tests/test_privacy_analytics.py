"""FR-08: public-profile analytics must not retain visitor identities."""

from backend.extensions import db
from backend.models import ProfileAnalytics, ShareableProfile
from backend.utils.security import anonymize_ip


def test_anonymize_ip_truncates_v4_and_v6():
    assert anonymize_ip("203.0.113.77") == "203.0.113.0"
    assert anonymize_ip("2001:db8:abcd:1234::1") == "2001:db8:abcd::"


def test_anonymize_ip_rejects_missing_or_invalid():
    assert anonymize_ip(None) is None
    assert anonymize_ip("") is None
    assert anonymize_ip("not-an-ip") is None


def test_public_profile_view_stores_no_identifying_visitor_data(client, make_user):
    user = make_user(email="analytics-owner@example.com")
    profile = ShareableProfile(
        user_id=user.id, slug="analytics-owner", is_public=True, is_active=True
    )
    db.session.add(profile)
    db.session.commit()

    response = client.get(
        "/api/public/analytics-owner",
        headers={
            "User-Agent": "pytest-agent/1.0",
            "Referer": "https://example.com/search?q=private+search+term",
        },
    )

    assert response.status_code == 200
    row = ProfileAnalytics.query.filter_by(profile_id=profile.id).one()
    assert row.user_agent is None
    # Test client connects from 127.0.0.1, which truncates to its /24 network.
    assert row.ip_address == "127.0.0.0"
    assert row.referrer == "https://example.com"


def test_owner_analytics_never_returns_raw_visitor_data(
    client, make_user, auth_headers
):
    user = make_user(email="analytics-reader@example.com")
    profile = ShareableProfile(
        user_id=user.id, slug="analytics-reader", is_public=True, is_active=True
    )
    db.session.add(profile)
    db.session.flush()
    db.session.add(
        ProfileAnalytics(
            profile_id=profile.id,
            ip_address="203.0.113.0",
            user_agent="a-raw-user-agent",
            referrer="https://example.com",
            session_id="a-session-id",
        )
    )
    db.session.commit()

    response = client.get(
        f"/api/profiles/analytics-reader/analytics", headers=auth_headers(user)
    )

    assert response.status_code == 200
    entry = response.get_json()["data"]["analytics"][0]
    assert "ip_address" not in entry
    assert "user_agent" not in entry
    assert "session_id" not in entry
