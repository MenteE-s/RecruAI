"""P6: retired profile handles redirect, are never reassigned, can be reclaimed."""

from backend.models import ProfileSlugHistory


def _change(client, headers, slug):
    return client.put(
        "/api/auth/me/profile-slug", json={"slug": slug}, headers=headers
    )


def test_old_slug_redirects_after_a_change(client, make_user, auth_headers):
    user = make_user(profile_slug="before-handle")

    assert _change(client, auth_headers(user), "after-handle").status_code == 200

    response = client.get("/api/in/before-handle")

    assert response.status_code == 200
    assert response.get_json()["redirect_slug"] == "after-handle"


def test_another_user_cannot_claim_a_retired_slug(client, make_user, auth_headers):
    owner = make_user(profile_slug="owned-before")
    _change(client, auth_headers(owner), "owned-after")
    other = make_user(profile_slug="other-handle")

    response = _change(client, auth_headers(other), "owned-before")

    assert response.status_code == 409
    assert ProfileSlugHistory.query.filter_by(slug="owned-before").count() == 1


def test_reclaiming_your_own_retired_slug_works(client, make_user, auth_headers):
    user = make_user(profile_slug="first-handle")
    _change(client, auth_headers(user), "second-handle")

    response = _change(client, auth_headers(user), "first-handle")

    assert response.status_code == 200
    # The reclaimed slug is current again, not history.
    assert ProfileSlugHistory.query.filter_by(slug="first-handle").count() == 0
    assert ProfileSlugHistory.query.filter_by(slug="second-handle").count() == 1


def test_unknown_slug_is_still_404(client):
    assert client.get("/api/in/never-existed-handle").status_code == 404
