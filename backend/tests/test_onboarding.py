"""Onboarding checklist: progress is computed from real rows, not flags."""

from backend.extensions import db
from backend.models import (
    Application,
    MockInterview,
    Post,
    SavedJob,
    Skill,
)


def _progress(client, headers):
    return client.get("/api/onboarding/progress", headers=headers).get_json()


def test_requires_auth(client):
    assert client.get("/api/onboarding/progress").status_code == 401


def test_a_fresh_user_starts_at_the_profile_step(client, auth_headers, make_user):
    # The fixture user is verified; unverified accounts never hold a token.
    body = _progress(client, auth_headers(make_user()))

    assert body["completed"] == 1
    assert body["total"] == 6
    assert body["all_done"] is False
    assert body["next_step"]["id"] == "profile_basics"
    assert all(step["to"].startswith("/") for step in body["steps"])


def test_progress_comes_from_real_rows(
    client, auth_headers, make_org, make_user
):
    user = make_user()
    user.headline = "Backend engineer"
    db.session.add(Skill(user_id=user.id, name="Python"))
    post = Post(organization_id=make_org().id, title="Engineer", status="active")
    db.session.add(post)
    db.session.flush()
    db.session.add(SavedJob(user_id=user.id, post_id=post.id))
    db.session.add(Application(user_id=user.id, post_id=post.id))
    db.session.add(MockInterview(user_id=user.id, status="completed"))
    db.session.commit()

    body = _progress(client, auth_headers(user))

    assert body["completed"] == 6
    assert body["all_done"] is True
    assert body["next_step"] is None


def test_the_next_step_is_the_first_unfinished_one(
    client, auth_headers, make_user
):
    user = make_user()  # verified
    db.session.add(Skill(user_id=user.id, name="Python"))
    db.session.commit()

    body = _progress(client, auth_headers(user))

    assert body["completed"] == 2  # email + skill
    assert body["next_step"]["id"] == "profile_basics"
