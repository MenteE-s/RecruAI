"""TOTP second factor: enroll, enable, disable, and the login challenge.

Flow:
  1. Password login on an MFA account returns a 5-minute challenge token
     (never an access/refresh pair).
  2. POST /auth/mfa/verify exchanges the challenge + TOTP (or a single-use
     recovery code) for the normal access token + refresh cookie.
  3. Enabling or disabling MFA bumps token_version and revokes every refresh
     family, so nothing issued before the change survives it.
"""

import json
from datetime import datetime, timedelta

from flask import current_app, jsonify, make_response, request
from flask_jwt_extended import (
    create_access_token,
    decode_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)

from .. import api_bp
from ...extensions import db
from ...models import RefreshToken, User, UserMFA
from ...utils.cache import block_jti
from ...utils.org_permissions import user_payload_with_access
from ...utils.security import log_security_event
from ...utils.secret_box import decrypt_secret, encrypt_secret
from ...utils.totp import (
    generate_recovery_codes,
    generate_secret,
    hash_recovery_code,
    provisioning_uri,
    verify_totp,
)
from .session import (
    _current_family_id,
    access_token_expires_in,
    create_session_tokens,
    issue_access_token,
    revoke_all_refresh_tokens,
    set_refresh_cookie,
)

CHALLENGE_TTL_MINUTES = 5
RECOVERY_CODE_COUNT = 10


def _me():
    try:
        return db.session.get(User, int(get_jwt_identity()))
    except (TypeError, ValueError):
        return None


def _pepper():
    return str(current_app.config.get("SECRET_KEY", ""))


def _load_codes(row):
    try:
        codes = json.loads((row.recovery_codes_hash if row else None) or "[]")
        return codes if isinstance(codes, list) else []
    except (TypeError, ValueError):
        return []


def _consume_recovery_code(row, code):
    target = hash_recovery_code(code, _pepper())
    codes = _load_codes(row)
    if target not in codes:
        return False
    codes.remove(target)
    row.recovery_codes_hash = json.dumps(codes)
    return True


def _check_second_factor(row, code):
    """True for a valid TOTP code, or for a recovery code (consumed once)."""
    secret = decrypt_secret(row.secret_enc)
    if secret and verify_totp(secret, code):
        row.last_used_at = datetime.utcnow()
        return True
    if _consume_recovery_code(row, code):
        row.last_used_at = datetime.utcnow()
        return True
    return False


@api_bp.route("/auth/mfa/status", methods=["GET"])
@jwt_required()
def mfa_status():
    user = _me()
    if not user:
        return jsonify({"error": "User not found"}), 404
    row = UserMFA.query.filter_by(user_id=user.id).first()
    return jsonify({
        "enabled": bool(row and row.enabled),
        "recovery_codes_left": len(_load_codes(row)) if row and row.enabled else 0,
    }), 200


@api_bp.route("/auth/mfa/setup", methods=["POST"])
@jwt_required()
def setup_mfa():
    """Create (or replace) an unconfirmed TOTP seed for the caller."""
    user = _me()
    if not user:
        return jsonify({"error": "User not found"}), 404
    row = UserMFA.query.filter_by(user_id=user.id).first()
    if row and row.enabled:
        return jsonify({"error": "MFA is already enabled"}), 400

    secret = generate_secret()
    if row is None:
        row = UserMFA(user_id=user.id)
        db.session.add(row)
    row.secret_enc = encrypt_secret(secret)
    row.enabled = False
    row.recovery_codes_hash = None
    db.session.commit()

    return jsonify({
        "secret": secret,
        "otpauth_url": provisioning_uri(secret, user.email),
    }), 200


@api_bp.route("/auth/mfa/enable", methods=["POST"])
@jwt_required()
def enable_mfa():
    """Confirm the seed with one code; returns single-use recovery codes."""
    user = _me()
    if not user:
        return jsonify({"error": "User not found"}), 404
    data = request.get_json(silent=True) or {}
    code = str(data.get("code") or "")

    row = UserMFA.query.filter_by(user_id=user.id).first()
    if row is None or not row.secret_enc:
        return jsonify({"error": "Start MFA setup first"}), 400
    if row.enabled:
        return jsonify({"error": "MFA is already enabled"}), 400
    secret = decrypt_secret(row.secret_enc)
    if not secret or not verify_totp(secret, code):
        log_security_event(
            "mfa_enable_failed", user_id=user.id, ip_address=request.remote_addr
        )
        return jsonify({"error": "Invalid code", "code": "invalid_mfa_code"}), 401

    codes = generate_recovery_codes(RECOVERY_CODE_COUNT)
    row.recovery_codes_hash = json.dumps(
        [hash_recovery_code(code, _pepper()) for code in codes]
    )
    row.enabled = True
    row.confirmed_at = datetime.utcnow()
    # The second factor changes the account's auth state: nothing issued
    # before it (access or refresh) may survive.
    user.token_version = int(user.token_version or 0) + 1
    revoke_all_refresh_tokens(user.id, commit=False)
    db.session.commit()

    log_security_event("mfa_enabled", user_id=user.id, ip_address=request.remote_addr)
    return jsonify({
        "message": "MFA enabled",
        "recovery_codes": codes,
        # The code just entered counts as a fresh proof.
        "access_token": issue_access_token(
            user, mfa_verified_at=datetime.utcnow()
        ),
        "expires_in": access_token_expires_in(),
    }), 200


@api_bp.route("/auth/mfa/disable", methods=["POST"])
@jwt_required()
def disable_mfa():
    """Turn MFA off. Requires the password AND a current code."""
    user = _me()
    if not user:
        return jsonify({"error": "User not found"}), 404
    data = request.get_json(silent=True) or {}
    password = data.get("password") or ""
    code = str(data.get("code") or "")

    if not user.check_password(password):
        log_security_event(
            "mfa_disable_bad_password", user_id=user.id, ip_address=request.remote_addr
        )
        return jsonify({"error": "Invalid password"}), 401

    row = UserMFA.query.filter_by(user_id=user.id).first()
    if row is None or not row.enabled:
        return jsonify({"error": "MFA is not enabled"}), 400
    if not _check_second_factor(row, code):
        db.session.commit()
        log_security_event(
            "mfa_disable_bad_code", user_id=user.id, ip_address=request.remote_addr
        )
        return jsonify({"error": "Invalid code", "code": "invalid_mfa_code"}), 401

    db.session.delete(row)
    user.token_version = int(user.token_version or 0) + 1
    revoke_all_refresh_tokens(user.id, commit=False)
    db.session.commit()

    log_security_event("mfa_disabled", user_id=user.id, ip_address=request.remote_addr)
    return jsonify({
        "message": "MFA disabled",
        "access_token": issue_access_token(user),
        "expires_in": access_token_expires_in(),
    }), 200


@api_bp.route("/auth/mfa/verify", methods=["POST"])
def verify_mfa_login():
    """Exchange a login challenge + second factor for a real session."""
    data = request.get_json(silent=True) or {}
    challenge = data.get("challenge_token") or ""
    code = str(data.get("code") or "")

    try:
        payload = decode_token(challenge)
    except Exception:
        return jsonify({
            "error": "Invalid or expired challenge. Sign in again.",
            "code": "invalid_mfa_challenge",
        }), 401
    if not payload.get("mfa_challenge"):
        return jsonify({
            "error": "Invalid or expired challenge. Sign in again.",
            "code": "invalid_mfa_challenge",
        }), 401

    try:
        user = db.session.get(User, int(payload.get("sub")))
    except (TypeError, ValueError):
        user = None
    if (
        user is None
        or user.deleted_at is not None
        or not user.email_verified
        or int(payload.get("ver", 0)) != int(user.token_version or 0)
    ):
        return jsonify({
            "error": "Invalid or expired challenge. Sign in again.",
            "code": "invalid_mfa_challenge",
        }), 401

    row = UserMFA.query.filter_by(user_id=user.id, enabled=True).first()
    if row is None:
        return jsonify({
            "error": "Invalid or expired challenge. Sign in again.",
            "code": "invalid_mfa_challenge",
        }), 401

    if not _check_second_factor(row, code):
        db.session.commit()
        log_security_event(
            "mfa_login_failed", user_id=user.id, ip_address=request.remote_addr
        )
        return jsonify({"error": "Invalid code", "code": "invalid_mfa_code"}), 401

    db.session.commit()
    # Burn the challenge (defense in depth; it only unlocks this one exchange).
    try:
        block_jti(payload.get("jti"), CHALLENGE_TTL_MINUTES * 60)
    except Exception:
        current_app.logger.exception("Failed to blocklist the MFA challenge")
    log_security_event(
        "mfa_login_success", user_id=user.id, ip_address=request.remote_addr
    )
    access_token, refresh_token = create_session_tokens(
        user, mfa_verified_at=datetime.utcnow()
    )
    response = make_response(jsonify({
        "access_token": access_token,
        "expires_in": access_token_expires_in(),
        "user": user_payload_with_access(user),
    }), 200)
    set_refresh_cookie(response, refresh_token)
    return response


@api_bp.route("/auth/mfa/step-up", methods=["POST"])
@jwt_required()
def step_up_mfa():
    """Re-prove the second factor for this session and mint a fresh token.

    Sensitive endpoints return 401 ``mfa_step_up_required`` when the last
    proof is older than STEP_UP_MAX_AGE_SECONDS; the client posts a code here
    and retries with the returned access token.
    """
    user = _me()
    if not user:
        return jsonify({"error": "User not found"}), 404
    data = request.get_json(silent=True) or {}
    code = str(data.get("code") or "")

    row = UserMFA.query.filter_by(user_id=user.id, enabled=True).first()
    if row is None:
        return jsonify({"error": "MFA is not enabled"}), 400
    if not _check_second_factor(row, code):
        db.session.commit()
        log_security_event(
            "mfa_step_up_failed", user_id=user.id, ip_address=request.remote_addr
        )
        return jsonify({"error": "Invalid code", "code": "invalid_mfa_code"}), 401

    now = datetime.utcnow()
    family_id = _current_family_id()
    if family_id:
        RefreshToken.query.filter_by(
            family_id=family_id, revoked_at=None
        ).update({"mfa_verified_at": now}, synchronize_session=False)
    db.session.commit()

    return jsonify({
        "access_token": issue_access_token(user, mfa_verified_at=now),
        "expires_in": access_token_expires_in(),
    }), 200


def create_mfa_challenge(user):
    """Short-lived token that can only be exchanged at /auth/mfa/verify.

    The JWT blocklist loader rejects any token carrying this claim, so it never
    works as an access token on a normal endpoint.
    """
    return create_access_token(
        identity=str(user.id),
        additional_claims={
            "mfa_challenge": True,
            "ver": int(user.token_version or 0),
        },
        expires_delta=timedelta(minutes=CHALLENGE_TTL_MINUTES),
    )
