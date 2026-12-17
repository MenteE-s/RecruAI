"""Step-up freshness for MFA-enabled accounts.

Access tokens carry ``mfa_at`` (epoch of the last proven second factor).
Sensitive mutations require that proof to be recent; otherwise the client is
told to re-verify at POST /api/auth/mfa/step-up.
"""

import time
from functools import wraps

from flask import jsonify
from flask_jwt_extended import get_jwt, get_jwt_identity

from ..extensions import db
from ..models import User, UserMFA

STEP_UP_MAX_AGE_SECONDS = 600


def _me():
    try:
        return db.session.get(User, int(get_jwt_identity()))
    except (TypeError, ValueError):
        return None


def mfa_requirement_satisfied(user, max_age_seconds=STEP_UP_MAX_AGE_SECONDS) -> bool:
    """True when the account has no MFA, or proved it recently enough."""
    row = UserMFA.query.filter_by(user_id=user.id, enabled=True).first()
    if row is None:
        return True
    try:
        proved_at = int(get_jwt().get("mfa_at") or 0)
    except Exception:
        proved_at = 0
    return proved_at > 0 and (time.time() - proved_at) <= max_age_seconds


def require_recent_mfa(max_age_seconds=STEP_UP_MAX_AGE_SECONDS):
    """Route guard for sensitive mutations. Apply after ``@jwt_required()``."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = _me()
            if user is not None and not mfa_requirement_satisfied(
                user, max_age_seconds
            ):
                return jsonify({
                    "error": "Confirm your second factor to continue.",
                    "code": "mfa_step_up_required",
                }), 401
            return fn(*args, **kwargs)

        return wrapper

    return decorator
