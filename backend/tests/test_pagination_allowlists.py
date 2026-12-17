"""Per-endpoint allowlists for filter/sort query parameters.

`get_request_filters` and `get_sorting_params` keep their blocklist floor, but
an endpoint that passes an allowlist must only ever see those fields. This is
what stops a list endpoint from becoming a query oracle over every column of
its model.
"""

from backend.models import User
from backend.utils.pagination import get_request_filters, get_sorting_params


def test_filter_allowlist_keeps_only_listed_fields(app):
    with app.test_request_context(
        "/api/users?name=a&role=individual&is_superadmin=true"
    ):
        filters = get_request_filters(User, allowed_fields={"name"})

    assert filters == {"name": "a"}


def test_filter_blocklist_still_applies_without_allowlist(app):
    with app.test_request_context(
        "/api/users?email=a@b.c&password_hash=x&role=individual"
    ):
        filters = get_request_filters(User)

    assert "email" not in filters
    assert "password_hash" not in filters
    assert filters["role"] == "individual"


def test_sort_allowlist_falls_back_to_default(app):
    with app.test_request_context("/api/users?sort_by=password_hash&sort_order=asc"):
        sort_by, sort_order = get_sorting_params(
            default_sort="created_at", allowed_sort_fields={"created_at", "name"}
        )

    assert (sort_by, sort_order) == ("created_at", "asc")


def test_sort_allowlist_keeps_allowed_field(app):
    with app.test_request_context("/api/users?sort_by=name&sort_order=asc"):
        sort_by, sort_order = get_sorting_params(
            allowed_sort_fields={"created_at", "name"}
        )

    assert (sort_by, sort_order) == ("name", "asc")


def test_invalid_sort_order_falls_back_to_default(app):
    with app.test_request_context("/api/users?sort_by=name&sort_order=sideways"):
        sort_by, sort_order = get_sorting_params(allowed_sort_fields={"name"})

    assert (sort_by, sort_order) == ("name", "desc")
