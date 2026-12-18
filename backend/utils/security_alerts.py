"""Burst-deduplicated security alert emails.

Best effort by design: with Redis unavailable (or in tests) nothing is sent,
so alerting can never break sign-in. Call these *after* the auth state has
been committed, because queueing the alert commits the session.

One burst = one email: the counter hits the threshold exactly once inside the
window. A second burst after the window starts a new counter.
"""

from flask import current_app

from ..extensions import db
from .cache import _build_key, counter_bump

BURST_WINDOW_SECONDS = 3600

THRESHOLDS = {
    "failed_login": 5,
    "lockout": 1,
    "refresh_reuse": 1,
}

REASONS = {
    "failed_login": "Several failed sign-in attempts were made on your account.",
    "lockout": (
        "Your account was temporarily locked after too many failed sign-in "
        "attempts."
    ),
    "refresh_reuse": (
        "An old sign-in session token was replayed, so every session in that "
        "family was signed out."
    ),
}


def maybe_alert(kind: str, user, ip_address: str = None) -> bool:
    """Queue one alert email per burst. True only when an email was queued."""
    threshold = THRESHOLDS.get(kind)
    if user is None or threshold is None or not getattr(user, "email", None):
        return False
    if not current_app.config.get("REDIS_ENABLED", True):
        return False

    count = counter_bump(
        _build_key("security_alert", f"{kind}:{user.id}"), BURST_WINDOW_SECONDS
    )
    if count != threshold:
        return False

    try:
        from .outbox import EMAIL_SECURITY_ALERT, enqueue_email

        enqueue_email(
            EMAIL_SECURITY_ALERT,
            user.email,
            {
                "name": user.name or "there",
                "reason": REASONS.get(kind, "Suspicious activity was detected."),
                "ip_address": ip_address or "",
            },
        )
        db.session.commit()
        return True
    except Exception:
        db.session.rollback()
        return False
