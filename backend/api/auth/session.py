"""Short-lived access tokens + rotating refresh-token sessions.

Design:
- Access tokens are 15-minute JWTs returned in JSON and kept in frontend memory.
- The refresh token is an opaque 384-bit value in an HttpOnly, Secure,
  SameSite=Lax cookie scoped to /api/auth. Only its SHA-256 hash is stored.
- Every refresh rotates the token. Reusing an old token outside a short
  concurrency grace window revokes the whole family (stolen-token detection).
- Logout and password changes revoke the family / every family for the user.
"""

from datetime import datetime, timedelta
import hashlib
import logging
import secrets

from flask import current_app, jsonify, make_response, request
from flask_jwt_extended import (
    create_access_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)

from .. import api_bp
from ...extensions import db
from ...models import RefreshToken, User
from ...utils.cache import CACHE_TTL, block_jti, invalidate_auth_cache
from ...utils.mfa_stepup import require_recent_mfa
from ...utils.timezone_utils import utc_iso
from ...utils.org_permissions import user_payload_with_access
from ...utils.security import log_security_event, origin_allowed

logger = logging.getLogger(__name__)


def _cookie_name():
    return current_app.config.get("REFRESH_COOKIE_NAME", "refresh_token")


def _cookie_path():
    return current_app.config.get("REFRESH_COOKIE_PATH", "/api/auth")


def _cookie_domain():
    return current_app.config.get("REFRESH_COOKIE_DOMAIN") or None


def _reuse_grace_seconds():
    try:
        return max(0, int(current_app.config.get("REFRESH_REUSE_GRACE_SECONDS", 10)))
    except (TypeError, ValueError):
        return 10


def _ttl_seconds():
    try:
        days = int(current_app.config.get("REFRESH_TOKEN_TTL_DAYS", 30))
    except (TypeError, ValueError):
        days = 30
    return max(1, days) * 24 * 60 * 60


def hash_refresh_token(raw_token: str) -> str:
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()


def _new_token_value() -> str:
    # 48 bytes -> 64 URL-safe characters; far beyond brute-force range.
    return secrets.token_urlsafe(48)


def _client_metadata():
    try:
        ua = (request.user_agent.string or "")[:255]
    except Exception:
        ua = ""
    return ua, (request.remote_addr or "")[:64]


def _create_refresh_row(user, family_id=None, now=None, mfa_verified_at=None):
    now = now or datetime.utcnow()
    raw_token = _new_token_value()
    ua, ip = _client_metadata()
    row = RefreshToken(
        user_id=user.id,
        family_id=family_id or secrets.token_hex(16),
        token_hash=hash_refresh_token(raw_token),
        expires_at=now + timedelta(seconds=_ttl_seconds()),
        created_at=now,
        user_agent=ua,
        ip_address=ip,
        mfa_verified_at=mfa_verified_at,
    )
    db.session.add(row)
    return raw_token, row


def access_token_expires_in() -> int:
    try:
        return int(current_app.config["JWT_ACCESS_TOKEN_EXPIRES"].total_seconds())
    except (KeyError, AttributeError, TypeError, ValueError):
        return 900


def _epoch(value):
    """Naive-UTC datetime -> epoch seconds (never local time)."""
    if not value:
        return None
    return int((value - datetime(1970, 1, 1)).total_seconds())


def issue_access_token(user, mfa_verified_at=None) -> str:
    claims = {
        "role": user.role,
        "organization_id": user.organization_id,
        "ver": int(user.token_version or 0),
    }
    epoch = _epoch(mfa_verified_at)
    if epoch:
        # When a second factor was last proven; step-up checks its age.
        claims["mfa_at"] = epoch
    return create_access_token(identity=str(user.id), additional_claims=claims)


def create_session_tokens(user, mfa_verified_at=None):
    """Create a new refresh family and access token. Commits the refresh row."""
    raw_refresh, _ = _create_refresh_row(user, mfa_verified_at=mfa_verified_at)
    db.session.commit()
    return issue_access_token(user, mfa_verified_at=mfa_verified_at), raw_refresh


def set_refresh_cookie(response, raw_token: str):
    response.set_cookie(
        _cookie_name(),
        raw_token,
        max_age=_ttl_seconds(),
        httponly=True,
        secure=bool(current_app.config.get("REFRESH_COOKIE_SECURE", False)),
        samesite=current_app.config.get("REFRESH_COOKIE_SAMESITE", "Lax"),
        path=_cookie_path(),
        domain=_cookie_domain(),
    )
    response.headers["Cache-Control"] = "no-store"
    return response


def clear_refresh_cookie(response):
    response.delete_cookie(
        _cookie_name(),
        path=_cookie_path(),
        domain=_cookie_domain(),
        secure=bool(current_app.config.get("REFRESH_COOKIE_SECURE", False)),
        httponly=True,
        samesite=current_app.config.get("REFRESH_COOKIE_SAMESITE", "Lax"),
    )
    return response


def _revoke_family(family_id: str, now=None):
    now = now or datetime.utcnow()
    RefreshToken.query.filter(
        RefreshToken.family_id == family_id,
        RefreshToken.revoked_at.is_(None),
    ).update({RefreshToken.revoked_at: now}, synchronize_session=False)


def revoke_refresh_family(family_id: str):
    if not family_id:
        return
    _revoke_family(family_id)
    db.session.commit()


def revoke_all_refresh_tokens(user_id: int, commit: bool = True):
    """Kill every refresh session for a user (password change/reset).

    Pass ``commit=False`` when the caller is already changing ``users`` in the
    same transaction so the password hash/version and the revocations land
    atomically.
    """
    if not user_id:
        return
    RefreshToken.query.filter(
        RefreshToken.user_id == user_id,
        RefreshToken.revoked_at.is_(None),
    ).update({RefreshToken.revoked_at: datetime.utcnow()}, synchronize_session=False)
    if commit:
        db.session.commit()


def revoke_cookie_family():
    """Revoke the family referenced by the current refresh cookie, if any."""
    raw = request.cookies.get(_cookie_name())
    if not raw:
        return False
    row = RefreshToken.query.filter_by(
        token_hash=hash_refresh_token(raw)
    ).first()
    if not row:
        return False
    revoke_refresh_family(row.family_id)
    return True


def _refresh_error(message: str, code: str, status: int = 401, clear_cookie: bool = True):
    response = jsonify({"error": message, "code": code})
    response.status_code = status
    response.headers["Cache-Control"] = "no-store"
    if clear_cookie:
        clear_refresh_cookie(response)
    return response


@api_bp.route("/auth/refresh", methods=["POST"])
def refresh_session():
    """Rotate the refresh cookie and mint a new short-lived access token."""
    if not origin_allowed():
        return _refresh_error(
            "Cross-origin refresh is not allowed.", "origin_not_allowed", 403,
            clear_cookie=False,
        )

    raw_token = request.cookies.get(_cookie_name())
    if not raw_token:
        return _refresh_error(
            "No refresh session. Please sign in.", "no_refresh_token", 401
        )

    token_hash = hash_refresh_token(raw_token)
    now = datetime.utcnow()
    # Row lock makes rotation atomic across gunicorn workers.
    row = RefreshToken.query.filter_by(token_hash=token_hash).with_for_update().first()

    if row is None:
        return _refresh_error(
            "This session is no longer valid. Please sign in.", "invalid_refresh_token", 401
        )

    if row.revoked_at is not None:
        return _refresh_error(
            "This session has been revoked. Please sign in.", "refresh_revoked", 401
        )

    if row.expires_at <= now:
        row.revoked_at = now
        db.session.commit()
        return _refresh_error(
            "This session has expired. Please sign in.", "refresh_expired", 401
        )

    if row.used_at is not None:
        age = max(0.0, (now - row.used_at).total_seconds())
        if age > _reuse_grace_seconds():
            _revoke_family(row.family_id, now)
            db.session.commit()
            from ...utils.auth_metrics import increment

            increment("refresh_reuse")
            try:
                from ...utils.security_alerts import maybe_alert

                maybe_alert(
                    "refresh_reuse",
                    db.session.get(User, row.user_id),
                    request.remote_addr,
                )
            except Exception:
                logger.exception("Failed to queue the refresh-reuse alert")
            try:
                log_security_event(
                    "refresh_token_reuse_detected",
                    user_id=row.user_id,
                    ip_address=request.remote_addr,
                    details={"family_id": row.family_id},
                )
            except Exception:
                logger.exception("Failed to log refresh-token reuse")
            return _refresh_error(
                "This session was already used. Please sign in again.",
                "refresh_reuse",
                401,
            )
        # Two tabs (or a retry racing a rotation) may present the same token
        # within seconds. Allow that without treating it as theft.
        logger.info(
            "refresh token reused inside grace window user=%s age=%.1fs",
            row.user_id,
            age,
        )

    user = db.session.get(User, row.user_id)
    if user is None or not user.email_verified or user.deleted_at is not None:
        _revoke_family(row.family_id, now)
        db.session.commit()
        return _refresh_error(
            "This session is no longer valid. Please sign in.", "refresh_user_invalid", 401
        )

    raw_refresh, new_row = _create_refresh_row(
        user,
        family_id=row.family_id,
        now=now,
        # A refresh must not launder a stale second-factor proof.
        mfa_verified_at=row.mfa_verified_at,
    )
    row.used_at = row.used_at or now
    db.session.add(new_row)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        logger.exception("Failed to rotate refresh token")
        return _refresh_error(
            "Could not refresh the session. Please try again.", "refresh_failed", 500
        )

    try:
        invalidate_auth_cache(user.id)
    except Exception:
        pass

    access_token = issue_access_token(
        user, mfa_verified_at=row.mfa_verified_at
    )
    response = jsonify({
        "access_token": access_token,
        "expires_in": access_token_expires_in(),
        "user": user_payload_with_access(user),
    })
    set_refresh_cookie(response, raw_refresh)
    return response


# --- Session/device management (A6) -----------------------------------------

MAX_LISTED_SESSIONS = 50


def _current_family_id():
    """Family id of the refresh cookie on this request, if it maps to a row."""
    raw = request.cookies.get(_cookie_name())
    if not raw:
        return None
    row = RefreshToken.query.filter_by(token_hash=hash_refresh_token(raw)).first()
    return row.family_id if row else None


def _block_current_access_token():
    """Blocklist this request's access JWT so revoking the current session is
    immediate instead of waiting for the 15-minute expiry."""
    try:
        jti = get_jwt().get("jti")
        exp = current_app.config.get("JWT_ACCESS_TOKEN_EXPIRES")
        try:
            ttl = int(exp.total_seconds())
        except (AttributeError, TypeError, ValueError):
            ttl = CACHE_TTL.get("jwt_blocklist", 900)
        block_jti(jti, max(ttl, 60))
    except Exception:
        logger.exception("Failed to blocklist the access token")


@api_bp.route("/auth/sessions", methods=["GET"])
@jwt_required()
def list_sessions():
    """The caller's active refresh-token families, newest activity first.

    One entry per login/device, not per rotated token. Token hashes are never
    returned; the family id is an opaque handle used only to revoke.
    """
    try:
        uid = int(get_jwt_identity())
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid user identity"}), 400

    now = datetime.utcnow()
    rows = (
        RefreshToken.query.filter(
            RefreshToken.user_id == uid,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > now,
        )
        .order_by(RefreshToken.created_at.desc())
        .limit(1000)
        .all()
    )

    current_family = _current_family_id()
    families = {}
    for row in rows:
        entry = families.get(row.family_id)
        last_seen = row.used_at or row.created_at
        if entry is None:
            # Rows are newest-first, so the first one carries the freshest
            # user agent / IP for the family.
            families[row.family_id] = {
                "id": row.family_id,
                "user_agent": row.user_agent,
                "ip_address": row.ip_address,
                "created_at": row.created_at,
                "last_used_at": last_seen,
                "expires_at": row.expires_at,
            }
        else:
            if row.created_at and row.created_at < entry["created_at"]:
                entry["created_at"] = row.created_at
            if last_seen and last_seen > entry["last_used_at"]:
                entry["last_used_at"] = last_seen
            if row.expires_at > entry["expires_at"]:
                entry["expires_at"] = row.expires_at

    sessions = sorted(
        families.values(),
        key=lambda item: item["last_used_at"] or datetime.min,
        reverse=True,
    )[:MAX_LISTED_SESSIONS]
    payload = [
        {
            "id": item["id"],
            "user_agent": item["user_agent"],
            "ip_address": item["ip_address"],
            "created_at": utc_iso(item["created_at"]),
            "last_used_at": utc_iso(item["last_used_at"]),
            "expires_at": utc_iso(item["expires_at"]),
            "current": item["id"] == current_family,
        }
        for item in sessions
    ]
    response = jsonify({"sessions": payload})
    response.headers["Cache-Control"] = "no-store"
    return response, 200


@api_bp.route("/auth/sessions/<family_id>", methods=["DELETE"])
@jwt_required()
@require_recent_mfa()
def revoke_session(family_id):
    """Revoke one of the caller's sessions. Another user's id is a 404."""
    try:
        uid = int(get_jwt_identity())
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid user identity"}), 400

    owned = RefreshToken.query.filter_by(
        family_id=family_id, user_id=uid
    ).first()
    if owned is None:
        # Same answer whether it never existed or belongs to someone else.
        return jsonify({"error": "Session not found"}), 404

    is_current = family_id == _current_family_id()
    _revoke_family(family_id)
    db.session.commit()
    log_security_event(
        "refresh_session_revoked",
        user_id=uid,
        ip_address=request.remote_addr,
        details={"family_id": family_id, "current": is_current},
    )

    response = make_response(jsonify({"message": "Session revoked"}), 200)
    if is_current:
        _block_current_access_token()
        clear_refresh_cookie(response)
    response.headers["Cache-Control"] = "no-store"
    return response
