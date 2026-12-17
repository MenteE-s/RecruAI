"""Invalid query-string filters must not 500.

`?post_id=undefined` used to reach ILIKE on an integer column and crash
the endpoint; values are now coerced to the column type or skipped.
"""

from backend.extensions import db
from backend.models import Application, Post


def test_public_post_list_ignores_filters_outside_the_allowlist(
    client, make_org
):
    """`description` is a real column but not an allowlisted query filter.

    Without the allowlist it would act as a free-text oracle over every job
    description (and sorting on it would be an expensive seq-scan order).
    """
    org = make_org()
    db.session.add_all([
        Post(organization_id=org.id, title="One", status="active", description="alpha"),
        Post(organization_id=org.id, title="Two", status="active", description="beta"),
    ])
    db.session.commit()

    response = client.get("/api/posts?description=alpha")

    assert response.status_code == 200
    titles = {post["title"] for post in response.get_json()["data"]}
    assert {"One", "Two"} <= titles


def test_invalid_filter_value_is_ignored(client, auth_headers, make_user):
    user = make_user()
    resp = client.get(
        f"/api/applications/user/{user.id}?post_id=undefined",
        headers=auth_headers(user),
    )
    assert resp.status_code == 200
    assert resp.get_json()["data"] == []


def test_valid_filter_still_filters(
    client, auth_headers, make_user, make_org
):
    user = make_user()
    org = make_org()
    post_a = Post(organization_id=org.id, title="A", status="active")
    post_b = Post(organization_id=org.id, title="B", status="active")
    db.session.add_all([post_a, post_b])
    db.session.commit()
    db.session.add(Application(user_id=user.id, post_id=post_a.id, status="pending"))
    db.session.commit()

    resp = client.get(
        f"/api/applications/user/{user.id}?post_id={post_a.id}",
        headers=auth_headers(user),
    )
    assert resp.status_code == 200
    assert len(resp.get_json()["data"]) == 1

    resp = client.get(
        f"/api/applications/user/{user.id}?post_id={post_b.id}",
        headers=auth_headers(user),
    )
    assert resp.status_code == 200
    assert resp.get_json()["data"] == []
