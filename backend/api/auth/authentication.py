from flask import request, jsonify, make_response, current_app
from flask_jwt_extended import (
    jwt_required,
    get_jwt_identity,
    get_jwt,
    unset_jwt_cookies,
)
from .. import api_bp
from ...extensions import db
from ...models import User
from ...utils.security import log_security_event, sanitize_input, sanitize_url, require_allowed_origin
from ...utils.mfa_stepup import require_recent_mfa
from ...utils.org_permissions import user_payload_with_access
from ...utils.kafka_service import kafka_service
from ...utils.cache import (
    cache_get,
    cache_set,
    invalidate_auth_cache,
    block_jti,
    _build_key,
    CACHE_TTL,
)
from .session import (
    access_token_expires_in,
    clear_refresh_cookie,
    create_session_tokens,
    revoke_all_refresh_tokens,
    revoke_cookie_family,
    set_refresh_cookie,
)

@api_bp.route("/auth/login", methods=["POST"])
@require_allowed_origin
def login():
    try:
        data = request.get_json()
    except Exception:
        log_security_event("invalid_json_request", ip_address=request.remote_addr)
        return jsonify({"error": "Invalid JSON in request body"}), 400

    if not data:
        return jsonify({"error": "email and password are required"}), 400

    email = sanitize_input(data.get("email", ""))
    password = data.get("password")

    if not email or not password:
        log_security_event("missing_credentials", ip_address=request.remote_addr)
        return jsonify({"error": "email and password are required"}), 400

    user = User.query.filter_by(email=email).first()

    if not user:
        log_security_event("login_attempt_unknown_user", ip_address=request.remote_addr, email=email)
        kafka_service.emit_event("user_login_failed", {"email": email, "reason": "unknown_user", "ip": request.remote_addr})
        from ...utils.auth_metrics import increment

        increment("login_failed", "unknown_user")
        return jsonify({"error": "invalid credentials"}), 401

    if user.is_account_locked():
        log_security_event("login_attempt_locked_account", user_id=user.id, ip_address=request.remote_addr, email=email)
        kafka_service.emit_event("user_login_failed", {"user_id": user.id, "email": email, "reason": "account_locked", "ip": request.remote_addr})
        from ...utils.auth_metrics import increment

        increment("lockout")
        # Tell the client how long the lock lasts so it can count down instead
        # of leaving the user at a dead end.
        from datetime import datetime

        from ...utils.timezone_utils import utc_iso

        retry_after = (
            max(1, int((user.locked_until - datetime.utcnow()).total_seconds()))
            if user.locked_until
            else None
        )
        return jsonify({
            "error": "Account is temporarily locked due to too many failed login attempts",
            "retry_after": retry_after,
            "locked_until": utc_iso(user.locked_until) if user.locked_until else None,
        }), 423

    if not user.check_password(password):
        log_security_event("login_failed", user_id=user.id, ip_address=request.remote_addr, email=email)
        db.session.commit()
        kafka_service.emit_event("user_login_failed", {"user_id": user.id, "email": email, "reason": "invalid_password", "ip": request.remote_addr})
        from ...utils.auth_metrics import increment

        increment("login_failed", "invalid_password")
        try:
            from ...utils.security_alerts import maybe_alert

            maybe_alert("failed_login", user, request.remote_addr)
            if user.is_account_locked():
                maybe_alert("lockout", user, request.remote_addr)
        except Exception:
            # Alerting is best effort; it must never change the login result.
            pass
        return jsonify({"error": "invalid credentials"}), 401

    if user.deleted_at is not None:
        log_security_event("login_blocked_deleted", user_id=user.id, ip_address=request.remote_addr)
        return jsonify({
            "error": "This account has been deleted.",
            "code": "account_deleted",
        }), 410

    if not user.email_verified:
        # Security: do not distinguish an unverified account from an invalid
        # login. Auto-sending a code here would also leak timing and account
        # state. Verification codes are requested through the dedicated OTP
        # flow instead.
        log_security_event("login_blocked_unverified", user_id=user.id, ip_address=request.remote_addr, email=email)
        kafka_service.emit_event("user_login_failed", {"email": email, "reason": "unverified", "ip": request.remote_addr})
        return jsonify({"error": "invalid credentials"}), 401

    # A second factor, when enrolled, comes before any session is created.
    from ...models import UserMFA
    from .mfa import create_mfa_challenge

    if UserMFA.query.filter_by(user_id=user.id, enabled=True).first():
        log_security_event(
            "login_mfa_challenge", user_id=user.id,
            ip_address=request.remote_addr,
        )
        return jsonify({
            "mfa_required": True,
            "challenge_token": create_mfa_challenge(user),
            "expires_in": 300,
        }), 200

    log_security_event("login_success", user_id=user.id, ip_address=request.remote_addr, email=email)
    kafka_service.emit_event("user_login_success", {
        "user_id": user.id,
        "email": email,
        "role": user.role,
        "organization_id": user.organization_id,
        "ip": request.remote_addr
    })
    db.session.commit()

    access_token, refresh_token = create_session_tokens(user)
    resp = make_response(jsonify({
        "access_token": access_token,
        "expires_in": access_token_expires_in(),
        "user": user_payload_with_access(user),
    }), 200)
    set_refresh_cookie(resp, refresh_token)
    return resp

@api_bp.route("/auth/password/change", methods=["POST"])
@jwt_required()
@require_recent_mfa()
def change_password():
    """Change password for the current user (requires current password).

    Bumps token_version so every token issued before the change is rejected,
    blocks the current JTI immediately, and clears the auth cache.
    """
    try:
        uid = int(get_jwt_identity())
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid user identity"}), 400
    user = db.session.get(User, uid)
    if not user:
        return jsonify({"error": "user not found"}), 404
    try:
        data = request.get_json()
    except Exception:
        return jsonify({"error": "Invalid JSON in request body"}), 400
    current_password = (data or {}).get("current_password", "") or ""
    new_password = (data or {}).get("new_password", "") or ""
    if not current_password or not new_password:
        return jsonify({"error": "current_password and new_password are required"}), 400
    if current_app.config.get("PASSWORD_BREACH_CHECK_ENABLED", True):
        from ...utils.password_breach import is_password_breached
        if is_password_breached(new_password):
            return jsonify({"error": "This password has appeared in a data breach. Please choose a different one."}), 400
    if not user.check_password(current_password):
        db.session.commit()
        log_security_event("password_change_failed", user_id=user.id, ip_address=request.remote_addr)
        return jsonify({"error": "Invalid current password"}), 401
    try:
        user.set_password(new_password)
        user.token_version = int(user.token_version or 0) + 1
        # A password change ends every refresh session, not just this tab.
        # Same transaction as the hash/version update so it cannot half-apply.
        revoke_all_refresh_tokens(user.id, commit=False)
        db.session.commit()
    except ValueError as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Failed to change password")
        return jsonify({"error": "Could not change password. Please try again."}), 500
    try:
        jti = get_jwt().get("jti")
        exp = current_app.config.get("JWT_ACCESS_TOKEN_EXPIRES")
        try:
            ttl = int(exp.total_seconds())
        except (AttributeError, TypeError, ValueError):
            ttl = CACHE_TTL.get("jwt_blocklist", 900)
        block_jti(jti, max(ttl, 60))
    except Exception:
        pass
    try:
        invalidate_auth_cache(user.id)
    except Exception:
        pass
    log_security_event("password_changed", user_id=user.id, ip_address=request.remote_addr)
    kafka_service.emit_event("password_changed", {"user_id": user.id, "ip": request.remote_addr})
    return jsonify({"message": "Password changed successfully"}), 200

@api_bp.route("/auth/logout", methods=["POST"])
@jwt_required(optional=True)
def logout():
    uid = get_jwt_identity()
    if uid:
        try:
            kafka_service.emit_event("user_logout", {"user_id": int(uid), "ip": request.remote_addr})
        except:
            pass
        # Security: revoke this token so it cannot be replayed until its
        # natural expiry. Without this, a logged-out (or stolen) JWT stays
        # valid for up to JWT_ACCESS_TOKEN_EXPIRES.
        try:
            jti = get_jwt().get("jti")
            exp = current_app.config.get("JWT_ACCESS_TOKEN_EXPIRES")
            try:
                ttl = int(exp.total_seconds())
            except (AttributeError, TypeError, ValueError):
                ttl = CACHE_TTL.get("jwt_blocklist", 900)
            block_jti(jti, max(ttl, 60))
        except Exception:
            pass
        try:
            invalidate_auth_cache(int(uid))
        except (TypeError, ValueError):
            pass

    # Revoke the opaque refresh family for this browser as well as the
    # access-token JTI. unset_jwt_cookies() clears legacy access/refresh
    # cookies from older deployments.
    try:
        revoke_cookie_family()
    except Exception:
        current_app.logger.exception("Failed to revoke refresh family on logout")
    resp = make_response(jsonify({"msg": "logged out"}), 200)
    clear_refresh_cookie(resp)
    unset_jwt_cookies(resp)
    resp.headers["Cache-Control"] = "no-store"
    return resp

@api_bp.route("/auth/me", methods=["GET"])
@jwt_required()
def get_me():
    uid = get_jwt_identity()
    try:
        user_id = int(uid)
    except (ValueError, TypeError):
        return jsonify({"error": "invalid user identity"}), 400

    # Hot path: frontend calls this on every navigation. Short-TTL Redis cache
    # (90s) with graceful fallback to DB when Redis is unavailable.
    cache_key = _build_key("auth_me", f"user_{user_id}")
    try:
        hit = cache_get(cache_key)
        if hit is not None:
            return jsonify(hit), 200
    except Exception:
        pass

    user = db.session.get(User, user_id)
    if not user:
        return jsonify({"error": "user not found"}), 404

    # Role is resolved live from team_members rather than trusted from a token
    # or client. Membership changes call invalidate_auth_cache().
    payload = {"user": user_payload_with_access(user)}
    try:
        cache_set(cache_key, payload, CACHE_TTL.get("auth_me", 90))
    except Exception:
        pass
    return jsonify(payload), 200

@api_bp.route("/auth/me", methods=["PUT"])
@jwt_required()
def update_me():
    uid = get_jwt_identity()
    try:
        user_id = int(uid)
        user = db.session.get(User, user_id)
        if not user:
            return jsonify({"error": "user not found"}), 404
    except (ValueError, TypeError):
        return jsonify({"error": "invalid user identity"}), 400

    try:
        data = request.get_json()
    except Exception:
        log_security_event("invalid_json_request", user_id=user.id, ip_address=request.remote_addr)
        return jsonify({"error": "Invalid JSON in request body"}), 400

    from ...utils.security import validate_request_size
    is_valid, error_msg = validate_request_size(data)
    if not is_valid:
        log_security_event("request_size_exceeded", user_id=user.id, ip_address=request.remote_addr, details={"error": error_msg})
        return jsonify({"error": error_msg}), 400

    allowed_fields = ['name', 'phone', 'location', 'website', 'linkedin', 'headline']

    for field in allowed_fields:
        if field in data:
            if field in ('website', 'linkedin'):
                value = sanitize_url(data[field]) if data[field] else None
                if data[field] and value is None:
                    return jsonify({"error": f"{field} must be an http(s) URL"}), 400
            else:
                value = sanitize_input(data[field]) if data[field] else None
            setattr(user, field, value)

    # Global-search opt-out. Handled separately because it is a real boolean,
    # not a sanitised string — passing "false" must not store truthy.
    if 'is_discoverable' in data:
        value = data['is_discoverable']
        if not isinstance(value, bool):
            return jsonify({"error": "is_discoverable must be true or false"}), 400
        user.is_discoverable = value

    if 'email' in data:
        # Security: addresses change only through the verified flow
        # (POST /auth/email/change-request + /auth/email/change-verify),
        # which proves ownership of the NEW address first.
        email = sanitize_input(data.get('email', '')) or ""
        if email and email != user.email:
            log_security_event("direct_email_change_blocked", user_id=user.id, ip_address=request.remote_addr, email=email)
            return jsonify({
                "error": "Email changes need verification. Request a code for the new address first.",
                "code": "email_change_requires_verification",
            }), 400

    try:
        db.session.commit()
        try:
            invalidate_auth_cache(user.id)
        except Exception:
            pass
        log_security_event("user_profile_updated", user_id=user.id, ip_address=request.remote_addr, details={"fields_updated": list(data.keys())})
        return jsonify({"user": user.to_dict()}), 200
    except Exception as e:
        db.session.rollback()
        log_security_event("user_profile_update_failed", user_id=user.id, ip_address=request.remote_addr, details={"error": str(e)})
        return jsonify({"error": "Failed to update profile"}), 500
