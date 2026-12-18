"""
Pagination utilities for RecruAI API endpoints
Provides efficient pagination for large datasets to prevent memory issues and improve performance.
"""

import base64
import json
from datetime import date, datetime

from flask import request
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    Integer,
    Numeric,
    and_,
    desc,
    inspect,
    or_,
)
from typing import Dict, List, Any, Tuple

# Columns that must never be filterable/sortable via request params.
# (Secrets and hashes must not be usable as query oracles.)
BLOCKED_QUERY_FIELDS = frozenset({
    "password_hash",
    "email",
    "phone",
    "tokens_used",
    "interviews_count",
    "failed_login_attempts",
    "locked_until",
    "last_login_at",
    "password_changed_at",
    "token_version",
    "referred_by_email",
    "referred_by_user_id",
})


def _escape_like(value: str) -> str:
    """Escape % _ \\ wildcards for LIKE queries to prevent filter bypass."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class Pagination:
    """Pagination utility class for SQLAlchemy queries"""

    def __init__(self, query, page: int = 1, per_page: int = 20, max_per_page: int = 100):
        """
        Initialize pagination

        Args:
            query: SQLAlchemy query object
            page: Current page number (1-based)
            per_page: Number of items per page
            max_per_page: Maximum allowed items per page
        """
        self.query = query
        self.page = max(1, page)
        self.per_page = min(max(1, per_page), max_per_page)
        self.max_per_page = max_per_page

    def paginate(self) -> Dict[str, Any]:
        """
        Execute paginated query and return results with metadata

        Returns:
            Dict containing items, pagination metadata, and total counts
        """
        # Calculate offset
        offset = (self.page - 1) * self.per_page

        # Get total count efficiently
        total = self.query.count()

        # Get paginated items
        items = self.query.offset(offset).limit(self.per_page).all()

        # Calculate pagination metadata
        total_pages = (total + self.per_page - 1) // self.per_page  # Ceiling division

        return {
            'items': items,
            'pagination': {
                'page': self.page,
                'per_page': self.per_page,
                'total': total,
                'total_pages': total_pages,
                'has_next': self.page < total_pages,
                'has_prev': self.page > 1,
                'next_page': self.page + 1 if self.page < total_pages else None,
                'prev_page': self.page - 1 if self.page > 1 else None
            }
        }


CURSOR_VERSION = 1
MAX_CURSOR_LENGTH = 512


def encode_cursor(values: Dict[str, Any]) -> str:
    """Opaque, URL-safe cursor. Clients must treat it as a black box."""
    payload = {"v": CURSOR_VERSION, **values}
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> Dict[str, Any]:
    """Decoded cursor, or {} for anything malformed/oversized (never raises)."""
    if not cursor or len(cursor) > MAX_CURSOR_LENGTH:
        return {}
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode()))
    except (ValueError, TypeError):
        return {}
    if not isinstance(payload, dict) or payload.get("v") != CURSOR_VERSION:
        return {}
    return payload


def _cursor_scalar(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def _restore_scalar(column, value):
    coltype = getattr(column, "type", None)
    if isinstance(coltype, DateTime):
        return datetime.fromisoformat(value)
    if isinstance(coltype, Date):
        return date.fromisoformat(value)
    return value


class CursorPagination:
    """Keyset pagination over ``(sort_column, id)``, same direction for both.

    Offset pagination degrades with table size and skips/duplicates rows while
    data changes underneath it. A cursor holds the last row's key, so the next
    page is an index range scan no matter how deep it is. The sort column
    should be non-null and indexed together with the primary key.
    """

    def __init__(
        self,
        query,
        model_class,
        sort_column: str,
        cursor: str = None,
        per_page: int = 20,
        max_per_page: int = 100,
        descending: bool = True,
    ):
        self.query = query
        self.model_class = model_class
        self.sort_column = sort_column
        self.cursor = cursor
        self.per_page = min(max(1, per_page), max_per_page)
        self.descending = descending

    def paginate(self) -> Dict[str, Any]:
        column = getattr(self.model_class, self.sort_column)
        direction = column.desc if self.descending else column.asc
        id_direction = (
            self.model_class.id.desc if self.descending else self.model_class.id.asc
        )
        query = self.query.order_by(direction(), id_direction())

        state = decode_cursor(self.cursor)
        if state and "value" in state and "id" in state:
            value = _restore_scalar(column, state["value"])
            last_id = state["id"]
            if self.descending:
                query = query.filter(or_(
                    column < value,
                    and_(column == value, self.model_class.id < last_id),
                ))
            else:
                query = query.filter(or_(
                    column > value,
                    and_(column == value, self.model_class.id > last_id),
                ))

        rows = query.limit(self.per_page + 1).all()
        has_more = len(rows) > self.per_page
        items = rows[: self.per_page]
        next_cursor = None
        if has_more and items:
            last = items[-1]
            next_cursor = encode_cursor({
                "value": _cursor_scalar(getattr(last, self.sort_column)),
                "id": last.id,
            })
        return {"items": items, "next_cursor": next_cursor, "has_more": has_more}


def get_pagination_params() -> Tuple[int, int]:
    """
    Extract pagination parameters from request args

    Returns:
        Tuple of (page, per_page)
    """
    try:
        page = int(request.args.get('page', 1))
    except (ValueError, TypeError):
        page = 1

    try:
        per_page = int(request.args.get('per_page', 20))
    except (ValueError, TypeError):
        per_page = 20

    return page, per_page


def paginated_response(items: List[Any], pagination: Dict[str, Any], item_serializer=None) -> Dict[str, Any]:
    """
    Create a standardized paginated response

    Args:
        items: List of items to serialize
        pagination: Pagination metadata dict
        item_serializer: Optional function to serialize individual items

    Returns:
        Dict with serialized items and pagination metadata
    """
    if item_serializer:
        serialized_items = [item_serializer(item) for item in items]
    else:
        # Try to call to_dict() method if available
        serialized_items = []
        for item in items:
            if hasattr(item, 'to_dict'):
                serialized_items.append(item.to_dict())
            else:
                serialized_items.append(item)

    return {
        'data': serialized_items,
        'pagination': pagination
    }


def _coerce_filter_value(column, value):
    """Cast a query-string filter to the column type, or reject it.

    Filters arrive as strings ("post_id=undefined"); comparing them against
    an integer column is a database error, so invalid values are skipped
    instead of bubbling up as a 500.

    Returns (ok, coerced_value).
    """
    if not isinstance(value, str):
        return True, value
    coltype = getattr(column, "type", None)
    if isinstance(coltype, Integer):
        try:
            return True, int(value)
        except (TypeError, ValueError):
            return False, None
    if isinstance(coltype, Boolean):
        low = value.lower()
        if low in ("true", "1"):
            return True, True
        if low in ("false", "0"):
            return True, False
        return False, None
    if isinstance(coltype, Float) or isinstance(coltype, Numeric):
        try:
            return True, float(value)
        except (TypeError, ValueError):
            return False, None
    if isinstance(coltype, DateTime) or isinstance(coltype, Date):
        from datetime import date, datetime

        try:
            parsed = datetime.fromisoformat(value)
        except ValueError:
            try:
                parsed = date.fromisoformat(value)
            except ValueError:
                return False, None
        return True, parsed
    return True, value


def apply_filters_and_sorting(query, model_class, filters: Dict[str, Any] = None, sort_by: str = None, sort_order: str = 'desc'):
    """
    Apply filters and sorting to a query

    Args:
        query: SQLAlchemy query object
        model_class: The model class for column access
        filters: Dict of field_name: value pairs for filtering
        sort_by: Field name to sort by
        sort_order: 'asc' or 'desc'

    Returns:
        Modified query object
    """
    # Relationships cannot be filtered with a simple column equality/ILIKE and
    # would otherwise 500 on public endpoints. Skip them rather than guessing a
    # join.
    relationship_names = set()
    if filters:
        try:
            relationship_names = {rel.key for rel in inspect(model_class).relationships}
        except Exception:
            relationship_names = set()

    # Apply filters
    if filters:
        for field, value in filters.items():
            if field in BLOCKED_QUERY_FIELDS or field in relationship_names:
                continue
            if hasattr(model_class, field) and value is not None:
                column = getattr(model_class, field)
                ok, value = _coerce_filter_value(column, value)
                if not ok:
                    continue
                # Handle different filter types
                if isinstance(value, str):
                    # Case-insensitive partial match for strings (escape wildcards)
                    query = query.filter(column.ilike(f'%{_escape_like(value)}%', escape='\\'))
                elif isinstance(value, list):
                    # IN clause for lists
                    query = query.filter(column.in_(value))
                else:
                    # Exact match for other types
                    query = query.filter(column == value)

    # Apply sorting
    if sort_by and sort_by not in BLOCKED_QUERY_FIELDS and sort_by not in relationship_names and hasattr(model_class, sort_by):
        column = getattr(model_class, sort_by)
        if sort_order.lower() == 'asc':
            query = query.order_by(column.asc())
        else:
            query = query.order_by(column.desc())
    else:
        # Default sorting by created_at if available, otherwise by id
        if hasattr(model_class, 'created_at'):
            query = query.order_by(desc(model_class.created_at))
        elif hasattr(model_class, 'id'):
            query = query.order_by(desc(model_class.id))

    return query


def get_request_filters(model_class, allowed_fields=None) -> Dict[str, Any]:
    """
    Extract filter parameters from request args based on model fields

    Args:
        model_class: The model class to check for valid filter fields
        allowed_fields: Optional allowlist of column names. When given, only
            these fields may be filtered on. Endpoints should pass one: the
            global blocklist is a floor, not a substitute for a per-endpoint
            decision about what a caller may use as a query oracle.

    Returns:
        Dict of valid filters
    """
    filters = {}
    valid_fields = [column.name for column in model_class.__table__.columns]

    for arg, value in request.args.items():
        # Skip pagination and sorting parameters
        if arg in ['page', 'per_page', 'sort_by', 'sort_order']:
            continue

        # Never allow filtering on sensitive columns
        if arg in BLOCKED_QUERY_FIELDS:
            continue

        # Per-endpoint allowlist, when supplied
        if allowed_fields is not None and arg not in allowed_fields:
            continue

        # Only include valid model fields
        if arg in valid_fields and value:
            # Try to convert to appropriate type
            column = getattr(model_class, arg)
            if hasattr(column.type, 'python_type'):
                try:
                    if column.type.python_type == bool:
                        filters[arg] = value.lower() in ('true', '1', 'yes')
                    elif column.type.python_type in (int, float):
                        filters[arg] = column.type.python_type(value)
                    else:
                        filters[arg] = value
                except (ValueError, TypeError):
                    # If conversion fails, treat as string
                    filters[arg] = value
            else:
                filters[arg] = value

    return filters


def get_sorting_params(default_sort: str = 'created_at', default_order: str = 'desc', allowed_sort_fields=None) -> Tuple[str, str]:
    """
    Extract sorting parameters from request args

    Args:
        default_sort: Sort column when none (or an invalid one) is requested.
        default_order: 'asc' or 'desc' when none (or an invalid one) is requested.
        allowed_sort_fields: Optional allowlist of column names. When given,
            anything else falls back to default_sort. Sorting by an arbitrary
            model column is both a query-cost and an enumeration vector.

    Returns:
        Tuple of (sort_by, sort_order)
    """
    sort_by = request.args.get('sort_by', default_sort)
    sort_order = request.args.get('sort_order', default_order)

    if allowed_sort_fields is not None and sort_by not in allowed_sort_fields:
        sort_by = default_sort

    # Validate sort_order
    if sort_order.lower() not in ['asc', 'desc']:
        sort_order = default_order

    return sort_by, sort_order


def paginate_query(query, page: int = None, per_page: int = None):
    """
    Convenience function to paginate a query

    Args:
        query: SQLAlchemy query object
        page: Page number (defaults to request param)
        per_page: Items per page (defaults to request param)

    Returns:
        Tuple of (items, pagination_dict)
    """
    if page is None or per_page is None:
        page, per_page = get_pagination_params()

    paginator = Pagination(query, page=page, per_page=per_page)
    result = paginator.paginate()

    return result['items'], result['pagination']