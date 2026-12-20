"""AP3: one application per candidate per job, enforced by the database."""

import pytest
from sqlalchemy.exc import IntegrityError

from backend.extensions import db
from backend.models import Application, Post


def _post(make_org):
    org = make_org()
    post = Post(organization_id=org.id, title="Engineer", status="active")
    db.session.add(post)
    db.session.commit()
    return post


def test_double_apply_creates_one_application(
    client, make_user, make_org, auth_headers
):
    user = make_user()
    post = _post(make_org)

    first = client.post(
        "/api/applications",
        json={"post_id": post.id},
        headers=auth_headers(user),
    )
    second = client.post(
        "/api/applications",
        json={"post_id": post.id},
        headers=auth_headers(user),
    )

    assert first.status_code == 201
    assert second.status_code == 400
    assert Application.query.filter_by(
        user_id=user.id, post_id=post.id
    ).count() == 1


def test_withdrawn_application_can_be_reopened(
    client, make_user, make_org, auth_headers
):
    """Withdrawing must not lock a candidate out of the job forever."""
    user = make_user()
    post = _post(make_org)
    application = Application(
        user_id=user.id,
        post_id=post.id,
        status="withdrawn",
        pipeline_stage="withdrawn",
    )
    db.session.add(application)
    db.session.commit()
    application_id = application.id

    response = client.post(
        "/api/applications",
        json={"post_id": post.id},
        headers=auth_headers(user),
    )

    assert response.status_code == 201
    db.session.expire_all()
    reopened = db.session.get(Application, application_id)
    assert reopened.status == "pending"
    assert reopened.pipeline_stage == "applied"
    assert Application.query.filter_by(
        user_id=user.id, post_id=post.id
    ).count() == 1


def test_live_application_returns_a_coded_error(
    client, make_user, make_org, auth_headers
):
    user = make_user()
    post = _post(make_org)
    db.session.add(Application(user_id=user.id, post_id=post.id))
    db.session.commit()

    response = client.post(
        "/api/applications",
        json={"post_id": post.id},
        headers=auth_headers(user),
    )

    assert response.status_code == 400
    assert response.get_json()["code"] == "already_applied"


def test_database_rejects_a_duplicate_row(make_user, make_org):
    user = make_user()
    post = _post(make_org)
    db.session.add(Application(user_id=user.id, post_id=post.id))
    db.session.commit()

    savepoint = db.session.begin_nested()
    db.session.add(Application(user_id=user.id, post_id=post.id))
    with pytest.raises(IntegrityError):
        db.session.flush()
    # Roll back to the savepoint, not the test's outer transaction.
    savepoint.rollback()


def test_a_different_candidate_can_still_apply(make_user, make_org):
    first = make_user(email="first-applicant@example.com")
    second = make_user(email="second-applicant@example.com")
    post = _post(make_org)

    db.session.add_all([
        Application(user_id=first.id, post_id=post.id),
        Application(user_id=second.id, post_id=post.id),
    ])
    db.session.commit()

    assert Application.query.filter_by(post_id=post.id).count() == 2
