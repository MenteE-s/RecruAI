"""Authorization matrix for user-owned resources.

For every endpoint that addresses a user-owned row, assert:

- anonymous            -> 401
- another signed-in user -> 403 or 404 (never 2xx)
- the owner            -> not 401/403

This is the regression net for IDOR bugs. When a new user-resource endpoint
is added, add it here (or to ``_assert_owner_only`` callers below).
"""

from datetime import datetime, timedelta

import pytest

from backend.extensions import db
from backend.models import Application, Interview, Notification, Post, SavedJob


def _assert_owner_only(client, auth_headers, owner, other, method, path):
    """anonymous denied, foreign user denied, owner allowed."""
    r = client.open(path, method=method)
    assert r.status_code == 401, f"{method} {path} anonymous: {r.status_code}"

    r = client.open(path, method=method, headers=auth_headers(other))
    assert r.status_code in (403, 404), (
        f"{method} {path} leaked to another user: {r.status_code}"
    )

    r = client.open(path, method=method, headers=auth_headers(owner))
    assert r.status_code not in (401, 403), (
        f"{method} {path} denied the owner: {r.status_code}"
    )


@pytest.fixture
def org_post(make_org):
    org = make_org()
    post = Post(organization_id=org.id, title="Backend Engineer", status="active")
    db.session.add(post)
    db.session.commit()
    return post


def test_saved_job_list_is_scoped_to_the_caller(client, auth_headers, make_user, org_post):
    owner = make_user()
    other = make_user()
    db.session.add(SavedJob(user_id=owner.id, post_id=org_post.id))
    db.session.commit()

    assert client.get(f"/api/saved-jobs/user/{owner.id}").status_code == 401

    r = client.get(f"/api/saved-jobs/user/{owner.id}", headers=auth_headers(other))
    assert r.status_code in (403, 404)

    r = client.get(f"/api/saved-jobs/user/{owner.id}", headers=auth_headers(owner))
    assert r.status_code == 200


def test_saved_job_delete_is_owner_only(client, auth_headers, make_user, org_post):
    owner = make_user()
    other = make_user()
    saved = SavedJob(user_id=owner.id, post_id=org_post.id)
    db.session.add(saved)
    db.session.commit()

    _assert_owner_only(
        client, auth_headers, owner, other, "DELETE", f"/api/saved-jobs/{saved.id}"
    )


def test_application_read_and_delete_are_owner_only(
    client, auth_headers, make_user, org_post
):
    owner = make_user()
    other = make_user()
    application = Application(user_id=owner.id, post_id=org_post.id, status="pending")
    db.session.add(application)
    db.session.commit()

    _assert_owner_only(
        client, auth_headers, owner, other, "GET", f"/api/applied-jobs/{application.id}"
    )
    _assert_owner_only(
        client,
        auth_headers,
        owner,
        other,
        "DELETE",
        f"/api/applied-jobs/{application.id}",
    )


def test_interview_read_and_delete_are_owner_only(client, auth_headers, make_user):
    owner = make_user()
    other = make_user()
    interview = Interview(
        title="Round 1",
        scheduled_at=datetime.utcnow() + timedelta(days=1),
        user_id=owner.id,
        status="scheduled",
    )
    db.session.add(interview)
    db.session.commit()

    _assert_owner_only(
        client, auth_headers, owner, other, "GET", f"/api/interviews/{interview.id}"
    )
    _assert_owner_only(
        client, auth_headers, owner, other, "DELETE", f"/api/interviews/{interview.id}"
    )


@pytest.mark.parametrize("action", ["read", "archive", "delete"])
def test_notification_actions_are_owner_only(
    client, auth_headers, make_user, action
):
    owner = make_user()
    other = make_user()
    notification = Notification(
        user_id=owner.id, type="system", title="Hello", message="World"
    )
    db.session.add(notification)
    db.session.commit()

    method = "DELETE" if action == "delete" else "PUT"
    _assert_owner_only(
        client,
        auth_headers,
        owner,
        other,
        method,
        f"/api/notifications/{notification.id}/{action}",
    )


def test_auth_identities_require_auth(client, auth_headers, make_user):
    assert client.get("/api/auth/identities").status_code == 401
    user = make_user()
    assert client.get("/api/auth/identities", headers=auth_headers(user)).status_code == 200
