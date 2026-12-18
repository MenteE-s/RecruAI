"""Keyset pagination: stable, gap-free walking and opaque cursors."""

from datetime import datetime, timedelta

import pytest

from backend.extensions import db
from backend.models import Notification
from backend.utils.pagination import CursorPagination, decode_cursor, encode_cursor


def _seed(user, count=5):
    base = datetime(2026, 1, 1, 12, 0, 0)
    rows = [
        Notification(
            user_id=user.id,
            type="t",
            title=f"N{i}",
            message="m",
            created_at=base + timedelta(minutes=i),
        )
        for i in range(count)
    ]
    db.session.add_all(rows)
    db.session.commit()
    return rows


def test_cursor_roundtrip():
    cursor = encode_cursor({"value": "2026-01-01T12:00:00", "id": 3})

    assert decode_cursor(cursor) == {
        "v": 1,
        "value": "2026-01-01T12:00:00",
        "id": 3,
    }


@pytest.mark.parametrize("bad", ["", "not-a-cursor", "a" * 1000, None])
def test_bad_cursors_decode_to_empty(bad):
    assert decode_cursor(bad) == {}


def test_walking_pages_covers_every_row_once(make_user):
    user = make_user()
    _seed(user, 5)

    seen = []
    cursor = None
    for _ in range(10):
        page = CursorPagination(
            Notification.query.filter_by(user_id=user.id),
            Notification,
            "created_at",
            cursor=cursor,
            per_page=2,
        ).paginate()
        seen.extend(row.id for row in page["items"])
        cursor = page["next_cursor"]
        if not page["has_more"]:
            break

    assert len(seen) == 5
    assert len(set(seen)) == 5
    stamps = [db.session.get(Notification, notification_id).created_at for notification_id in seen]
    assert stamps == sorted(stamps, reverse=True)


def test_ties_on_the_sort_column_do_not_drop_rows(make_user):
    user = make_user()
    same = datetime(2026, 2, 2, 9, 0, 0)
    db.session.add_all([
        Notification(
            user_id=user.id, type="t", title=f"T{i}", message="m", created_at=same
        )
        for i in range(4)
    ])
    db.session.commit()

    first = CursorPagination(
        Notification.query.filter_by(user_id=user.id),
        Notification,
        "created_at",
        per_page=2,
    ).paginate()
    second = CursorPagination(
        Notification.query.filter_by(user_id=user.id),
        Notification,
        "created_at",
        cursor=first["next_cursor"],
        per_page=2,
    ).paginate()

    ids = [row.id for row in first["items"] + second["items"]]
    assert len(ids) == len(set(ids)) == 4


def test_endpoint_cursor_mode_is_opt_in(client, make_user, auth_headers):
    user = make_user()
    _seed(user, 3)

    legacy = client.get("/api/notifications?per_page=2", headers=auth_headers(user))
    assert legacy.status_code == 200
    assert "next_cursor" not in legacy.get_json()["pagination"]

    first = client.get(
        "/api/notifications?per_page=2&cursor=", headers=auth_headers(user)
    ).get_json()
    assert first["pagination"]["has_more"] is True

    second = client.get(
        f"/api/notifications?per_page=2&cursor={first['pagination']['next_cursor']}",
        headers=auth_headers(user),
    ).get_json()

    first_ids = {item["id"] for item in first["data"]}
    second_ids = {item["id"] for item in second["data"]}
    assert first_ids and second_ids
    assert not (first_ids & second_ids)
