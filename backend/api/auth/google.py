"""Sign in / sign up with Google (Google Identity Services ID token).

Flow: the SPA obtains an ID token from Google and POSTs it as
``{"credential": "<id token>"}``. We verify it server-side (see
``utils/google_oidc.py``) and then either resolve the linked identity, link a
verified existing account, or create a new individual account. The session
issued is identical to a password login: short-lived access JWT + rotating
refresh cookie (see ``session.py``).
"""

from datetime import datetime

from flask import current_app, jsonify, make_response, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from .. import api_bp
from ...extensions import db
from ...models import AuthIdentity, User
from ...utils.google_oidc import verify_google_id_token
from ...utils.kafka_service import kafka_service
from ...utils.org_permissions import user_payload_with_access
from ...utils.security import log_security_event
from ...utils.slug import generate_unique_slug
from .session import (
    _origin_allowed,
    access_token_expires_in,
    create_session_tokens,
    set_refresh_cookie,
)


def _auth_response(user, status=200):
    access_token, refresh_token = create_session_tokens(user)
    resp = make_response(
        jsonify(
            {
                "access_token": access_token,
                "expires_in": access_token_expires_in(),
                "user": user_payload_with_access(user),
            }
        ),
        status,
    )
    set_refresh_cookie(resp, refresh_token)
    return resp


@api_bp.route("/auth/google", methods=["POST"])
def google_login():
    """Exchange a Google ID token for a RecruAI session."""
    if not _origin_allowed():
        return (
            jsonify(
                {
                    "error": "Cross-origin request is not allowed.",
                    "code": "origin_not_allowed",
                }
            ),
            403,
        )

    if not current_app.config.get("GOOGLE_OAUTH_ENABLED"):
        return (
            jsonify(
                {
                    "error": "Google sign-in is not available.",
                    "code": "google_disabled",
                }
            ),
            404,
        )

    try:
        data = request.get_json()
    except Exception:
        return jsonify({"error": "Invalid JSON in request body"}), 400

    credential = (data or {}).get("credential")
    if not credential:
        return jsonify({"error": "credential is required"}), 400

    try:
        claims = verify_google_id_token(
            credential, current_app.config.get("GOOGLE_CLIENT_ID")
        )
    except Exception:
        # Same generic answer for every failure; details only in the log.
        log_security_event(
            "google_login_failed",
            ip_address=request.remote_addr,
            details={"reason": "invalid_token"},
        )
        return (
            jsonify(
                {
                    "error": "Could not verify your Google account. Please try again.",
                    "code": "google_auth_failed",
                }
            ),
            401,
        )

    sub = claims["sub"]
    email = (claims.get("email") or "").strip().lower()
    now = datetime.utcnow()

    identity = AuthIdentity.query.filter_by(
        provider="google", provider_user_id=sub
    ).first()

    if identity is not None:
        user = db.session.get(User, identity.user_id)
        if user is None or user.deleted_at is not None:
            log_security_event(
                "google_login_blocked",
                ip_address=request.remote_addr,
                details={"reason": "identity_user_missing"},
            )
            return (
                jsonify({"error": "Could not sign you in. Please try again."}),
                401,
            )
        identity.last_login_at = now
    else:
        user = User.query.filter_by(email=email).first()

        if user is not None and user.deleted_at is not None:
            return (
                jsonify(
                    {"error": "This account has been deleted.", "code": "account_deleted"}
                ),
                410,
            )

        # Never take over an unverified account: the owner of the Google
        # email must first prove the local account (password/OTP) and link
        # from settings instead.
        if user is not None and not user.email_verified:
            log_security_event(
                "google_login_link_blocked",
                user_id=user.id,
                ip_address=request.remote_addr,
                details={"reason": "local_account_unverified"},
            )
            return (
                jsonify(
                    {
                        "error": "An account with this email exists. Sign in with your password first, then connect Google from settings.",
                        "code": "link_requires_login",
                    }
                ),
                409,
            )

        if user is None:
            user = User(
                email=email,
                name=(claims.get("name") or email.split("@")[0])[:120],
                role="individual",
                plan="trial",
                email_verified=True,
                email_verified_at=now,
            )
            try:
                user.profile_slug = generate_unique_slug(User)
            except RuntimeError:
                return (
                    jsonify(
                        {"error": "Could not create your account. Please try again."}
                    ),
                    500,
                )
            db.session.add(user)
            db.session.flush()

        identity = AuthIdentity(
            provider="google",
            provider_user_id=sub,
            user_id=user.id,
            email=email,
        )
        db.session.add(identity)

    identity.email = email or identity.email

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        # A concurrent first login may have won the identity insert race.
        identity = AuthIdentity.query.filter_by(
            provider="google", provider_user_id=sub
        ).first()
        user = db.session.get(User, identity.user_id) if identity else None
        if user is None:
            current_app.logger.exception("Failed to complete Google login")
            return (
                jsonify({"error": "Could not sign you in. Please try again."}),
                500,
            )

    log_security_event(
        "google_login_success",
        user_id=user.id,
        ip_address=request.remote_addr,
        email=user.email,
    )
    try:
        kafka_service.emit_event(
            "user_login_success",
            {
                "user_id": user.id,
                "email": user.email,
                "role": user.role,
                "organization_id": user.organization_id,
                "ip": request.remote_addr,
                "method": "google",
            },
        )
    except Exception:
        current_app.logger.debug("Kafka emit failed for Google login", exc_info=True)

    return _auth_response(user)


def _current_user():
    """Resolve the JWT subject to a live User, or None."""
    try:
        uid = int(get_jwt_identity())
    except (TypeError, ValueError):
        return None
    return db.session.get(User, uid)


@api_bp.route("/auth/identities", methods=["GET"])
@jwt_required()
def list_auth_identities():
    """List the external identities connected to the signed-in account."""
    user = _current_user()
    if user is None or user.deleted_at is not None:
        return jsonify({"error": "user not found"}), 404

    identities = (
        AuthIdentity.query.filter_by(user_id=user.id)
        .order_by(AuthIdentity.created_at)
        .all()
    )
    return (
        jsonify(
            {
                "identities": [
                    {
                        "provider": i.provider,
                        "email": i.email,
                        "created_at": i.created_at.isoformat() if i.created_at else None,
                        "last_login_at": (
                            i.last_login_at.isoformat() if i.last_login_at else None
                        ),
                    }
                    for i in identities
                ],
                # The UI needs this to refuse unlinking the last way in.
                "has_password": bool(user.password_hash),
            }
        ),
        200,
    )


@api_bp.route("/auth/google/link", methods=["POST"])
@jwt_required()
def link_google_identity():
    """Connect a Google account to the signed-in user."""
    if not _origin_allowed():
        return (
            jsonify(
                {
                    "error": "Cross-origin request is not allowed.",
                    "code": "origin_not_allowed",
                }
            ),
            403,
        )
    if not current_app.config.get("GOOGLE_OAUTH_ENABLED"):
        return (
            jsonify({"error": "Google sign-in is not available.", "code": "google_disabled"}),
            404,
        )

    user = _current_user()
    if user is None or user.deleted_at is not None:
        return jsonify({"error": "user not found"}), 401

    try:
        data = request.get_json()
    except Exception:
        return jsonify({"error": "Invalid JSON in request body"}), 400
    credential = (data or {}).get("credential")
    if not credential:
        return jsonify({"error": "credential is required"}), 400

    try:
        claims = verify_google_id_token(
            credential, current_app.config.get("GOOGLE_CLIENT_ID")
        )
    except Exception:
        log_security_event(
            "google_link_failed",
            user_id=user.id,
            ip_address=request.remote_addr,
            details={"reason": "invalid_token"},
        )
        return (
            jsonify(
                {
                    "error": "Could not verify your Google account. Please try again.",
                    "code": "google_auth_failed",
                }
            ),
            401,
        )

    email = (claims.get("email") or "").strip().lower()
    # Only link the Google identity whose verified email matches this
    # account: a stolen session must not be able to attach an attacker's
    # Google login and keep access after the token expires.
    if email != (user.email or "").strip().lower():
        log_security_event(
            "google_link_failed",
            user_id=user.id,
            ip_address=request.remote_addr,
            details={"reason": "email_mismatch"},
        )
        return (
            jsonify(
                {
                    "error": "That Google account's email doesn't match your RecruAI account.",
                    "code": "google_email_mismatch",
                }
            ),
            409,
        )

    existing = AuthIdentity.query.filter_by(
        provider="google", provider_user_id=claims["sub"]
    ).first()
    if existing is not None:
        if existing.user_id == user.id:
            return jsonify({"message": "Google account already connected"}), 200
        return (
            jsonify(
                {
                    "error": "That Google account is already connected to another account.",
                    "code": "google_already_linked",
                }
            ),
            409,
        )

    db.session.add(
        AuthIdentity(
            provider="google",
            provider_user_id=claims["sub"],
            user_id=user.id,
            email=email,
            last_login_at=datetime.utcnow(),
        )
    )
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return (
            jsonify({"error": "Could not connect Google. Please try again."}),
            500,
        )

    log_security_event(
        "google_identity_linked", user_id=user.id, ip_address=request.remote_addr
    )
    return jsonify({"message": "Google account connected"}), 200


@api_bp.route("/auth/identities/google", methods=["DELETE"])
@jwt_required()
def unlink_google_identity():
    """Disconnect Google, unless it is the account's only way in."""
    user = _current_user()
    if user is None or user.deleted_at is not None:
        return jsonify({"error": "user not found"}), 401

    identity = AuthIdentity.query.filter_by(
        provider="google", user_id=user.id
    ).first()
    if identity is None:
        return jsonify({"error": "No connected Google account"}), 404

    other_identities = AuthIdentity.query.filter(
        AuthIdentity.user_id == user.id, AuthIdentity.id != identity.id
    ).count()
    if not user.password_hash and other_identities == 0:
        return (
            jsonify(
                {
                    "error": "Set a password before disconnecting Google - it is your only way to sign in.",
                    "code": "last_auth_method",
                }
            ),
            400,
        )

    db.session.delete(identity)
    db.session.commit()
    log_security_event(
        "google_identity_unlinked", user_id=user.id, ip_address=request.remote_addr
    )
    return jsonify({"message": "Google account disconnected"}), 200
