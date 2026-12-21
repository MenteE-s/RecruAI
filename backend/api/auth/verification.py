import time
from datetime import datetime

from flask import request, jsonify, make_response, current_app

from .. import api_bp
from ...extensions import db
from ...models import User
from ...utils.security import log_security_event, sanitize_input, require_allowed_origin
from ...utils.kafka_service import kafka_service
from ...utils.org_permissions import user_payload_with_access
from ...utils.otp import issue_otp, check_otp, OTP_TTL_MINUTES
from ...utils.outbox import enqueue_email, EMAIL_OTP
from ...utils.email_service import maybe_dev_log_otp
from .session import access_token_expires_in, create_session_tokens, set_refresh_cookie


def _send_otp(user):
    """Issue a code and queue the email. Returns (http_status, payload).

    Delivery is asynchronous: the request only commits the OTP row + outbox
    row and returns. The outbox worker sends via Resend with retries, so a
    mail outage never blocks registration or login.
    """
    code, err = issue_otp(user)
    if err:
        if err.startswith("cooldown:"):
            wait = err.split(":", 1)[1]
            return 429, {"error": f"Please wait {wait}s before requesting a new code", "retry_after": int(wait)}
        return 429, {"error": "Too many codes requested. Please try again later."}
    enqueue_email(EMAIL_OTP, user.email, {"name": user.name, "code": code})
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        log_security_event("otp_enqueue_failed", user_id=user.id, ip_address=request.remote_addr,
                           email=user.email)
        return 502, {"error": "Could not queue the code. Please try again."}
    # Dev without Resend: the worker cannot deliver, so keep the local log.
    maybe_dev_log_otp(user.email, code)
    log_security_event("otp_sent", user_id=user.id, ip_address=request.remote_addr, email=user.email)
    from ...utils.auth_metrics import increment

    increment("otp_sent")
    return 200, {"message": "Verification code sent", "expires_in_minutes": OTP_TTL_MINUTES}


GENERIC_OTP_MESSAGE = "If an account exists for this email, a code was sent."
# Anti-enumeration floor: sending an email + commit is measurably slower than
# the unknown-address path. Deliberately small; rate limits do the real work.
MIN_OTP_RESPONSE_SECONDS = 0.45


def _generic_otp_response(started_at):
    remaining = MIN_OTP_RESPONSE_SECONDS - (time.monotonic() - started_at)
    if remaining > 0:
        time.sleep(remaining)
    return jsonify({"message": GENERIC_OTP_MESSAGE}), 200


@api_bp.route("/auth/otp/request", methods=["POST"])
def request_email_otp():
    started_at = time.monotonic()
    try:
        data = request.get_json()
    except Exception:
        return jsonify({"error": "Invalid JSON in request body"}), 400
    email = sanitize_input((data or {}).get("email", ""))
    if not email:
        return jsonify({"error": "email is required"}), 400
    user = User.query.filter_by(email=email).first()
    if not user or user.deleted_at is not None:
        log_security_event("otp_request_unknown_email", ip_address=request.remote_addr, email=email)
        return _generic_otp_response(started_at)
    if user.email_verified:
        # Never say "already verified": that confirms the address exists.
        log_security_event(
            "otp_request_already_verified",
            user_id=user.id,
            ip_address=request.remote_addr,
        )
        return _generic_otp_response(started_at)
    status, payload = _send_otp(user)
    if status != 200:
        # Cooldown / rate limit is logged, not shown: the response must not
        # differ between a real account and a made-up address.
        log_security_event(
            "otp_request_throttled",
            user_id=user.id,
            ip_address=request.remote_addr,
            details={"status": status, "payload": payload},
        )
    return _generic_otp_response(started_at)


@api_bp.route("/auth/otp/verify", methods=["POST"])
@require_allowed_origin
def verify_email_otp():
    try:
        data = request.get_json()
    except Exception:
        return jsonify({"error": "Invalid JSON in request body"}), 400
    payload = data or {}
    email = sanitize_input(payload.get("email", ""))
    code = str(payload.get("code", "") or "").strip()
    if not email or not code:
        return jsonify({"error": "email and code are required"}), 400
    user = User.query.filter_by(email=email).first()
    if not user or user.deleted_at is not None:
        return jsonify({"error": "Invalid code"}), 400
    if user.email_verified:
        return jsonify({"error": "Email is already verified. Please sign in."}), 400

    ok, err = check_otp(user, code)
    if not ok:
        log_security_event("otp_verify_failed", user_id=user.id, ip_address=request.remote_addr,
                           email=email, details={"reason": err})
        messages = {
            "no_code": "No active code. Please request a new one.",
            "expired": "Code expired. Please request a new one.",
            "locked": "Too many wrong attempts. Please request a new code.",
            "invalid": "Invalid code. Please try again.",
        }
        return jsonify({"error": messages.get(err, "Invalid code")}), 400

    # First verification: flip the flag, greet, announce.
    user.email_verified = True
    user.email_verified_at = datetime.utcnow()
    db.session.commit()
    log_security_event("email_verified", user_id=user.id, ip_address=request.remote_addr, email=email)
    try:
        kafka_service.emit_event("email_verified", {
            "user_id": user.id, "email": email, "role": user.role,
            "organization_id": user.organization_id, "ip": request.remote_addr,
        })
    except Exception:
        current_app.logger.debug("Failed to emit email_verified event", exc_info=True)

    # The greeting mail must never block sign-in: queue it and let the
    # outbox worker deliver with retries.
    try:
        from ...utils.outbox import enqueue_email, EMAIL_WELCOME

        enqueue_email(EMAIL_WELCOME, user.email, {"name": user.name, "role": user.role})
        db.session.commit()
    except Exception:
        db.session.rollback()
        current_app.logger.debug("Failed to queue welcome email", exc_info=True)

    access_token, refresh_token = create_session_tokens(user)
    resp = make_response(jsonify({
        "access_token": access_token,
        "expires_in": access_token_expires_in(),
        "user": user_payload_with_access(user),
    }), 200)
    set_refresh_cookie(resp, refresh_token)
    return resp
