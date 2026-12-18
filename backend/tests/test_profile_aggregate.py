"""GET /api/profile/me: one round trip, caller-scoped, ETag-revalidated."""

from backend.extensions import db
from backend.models import Experience, Skill


def test_aggregate_returns_only_the_callers_sections(client, make_user, auth_headers):
    user = make_user(email="aggregate@example.com")
    other = make_user(email="aggregate-other@example.com")
    db.session.add_all([
        Skill(user_id=user.id, name="Python"),
        Experience(user_id=user.id, title="Engineer", company="Acme"),
        Skill(user_id=other.id, name="Should-Not-Leak"),
    ])
    db.session.commit()

    response = client.get("/api/profile/me", headers=auth_headers(user))

    assert response.status_code == 200
    data = response.get_json()
    assert [skill["name"] for skill in data["skills"]] == ["Python"]
    assert data["experiences"][0]["title"] == "Engineer"
    assert response.headers["ETag"].startswith('W/"')
    assert response.headers["Cache-Control"] == "private, no-cache"


def test_requires_authentication(client):
    assert client.get("/api/profile/me").status_code == 401


def test_etag_revalidates_an_unchanged_profile(client, make_user, auth_headers):
    user = make_user(email="etag@example.com")
    db.session.add(Skill(user_id=user.id, name="Python"))
    db.session.commit()

    first = client.get("/api/profile/me", headers=auth_headers(user))
    second = client.get(
        "/api/profile/me",
        headers={**auth_headers(user), "If-None-Match": first.headers["ETag"]},
    )

    assert second.status_code == 304
    assert second.get_data(as_text=True) == ""


def test_etag_changes_when_a_section_changes(client, make_user, auth_headers):
    user = make_user(email="etag-change@example.com")
    db.session.add(Skill(user_id=user.id, name="Python"))
    db.session.commit()
    first = client.get("/api/profile/me", headers=auth_headers(user))

    db.session.add(Skill(user_id=user.id, name="Flask"))
    db.session.commit()
    second = client.get(
        "/api/profile/me",
        headers={**auth_headers(user), "If-None-Match": first.headers["ETag"]},
    )

    assert second.status_code == 200
    assert len(second.get_json()["skills"]) == 2
    assert second.headers["ETag"] != first.headers["ETag"]
