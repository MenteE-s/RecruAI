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
