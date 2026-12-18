"""A5: TOTP enrollment, login challenge, recovery codes, disable."""

from backend.models import UserMFA
from backend.utils.totp import totp

PASSWORD = "TestPass123"


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


def _login(client, email):
    return client.post(
        "/api/auth/login", json={"email": email, "password": PASSWORD}
    )


def _enable_mfa(client, user):
    login = _login(client, user.email)
    assert login.status_code == 200
    token = login.get_json()["access_token"]

    setup = client.post("/api/auth/mfa/setup", headers=_bearer(token))
    assert setup.status_code == 200
    secret = setup.get_json()["secret"]

    enabled = client.post(
        "/api/auth/mfa/enable",
        json={"code": totp(secret)},
        headers=_bearer(token),
    )
    assert enabled.status_code == 200, enabled.get_json()
    body = enabled.get_json()
    return secret, body["recovery_codes"], body["access_token"]


def test_enable_returns_recovery_codes_and_status(client, make_user):
    user = make_user(email="mfa-enable@example.com")
    _secret, codes, token = _enable_mfa(client, user)

    assert len(codes) == 10
    status = client.get("/api/auth/mfa/status", headers=_bearer(token)).get_json()
    assert status == {"enabled": True, "recovery_codes_left": 10}


def test_login_returns_a_challenge_not_a_session(app, client, make_user):
    user = make_user(email="mfa-login@example.com")
    secret, _codes, _token = _enable_mfa(client, user)

    other = app.test_client()
    login = _login(other, user.email)
    body = login.get_json()

    assert login.status_code == 200
    assert body["mfa_required"] is True
    assert "access_token" not in body
    challenge = body["challenge_token"]

    # A challenge token is not an access token.
    assert other.get("/api/auth/me", headers=_bearer(challenge)).status_code == 401
    # Wrong code changes nothing.
    wrong = other.post(
        "/api/auth/mfa/verify",
        json={"challenge_token": challenge, "code": "000000"},
    )
    assert wrong.status_code == 401
    assert other.get_cookie("refresh_token", path="/api/auth") is None
    # Right code opens the session.
    ok = other.post(
        "/api/auth/mfa/verify",
        json={"challenge_token": challenge, "code": totp(secret)},
    )
    assert ok.status_code == 200
    assert ok.get_json()["access_token"]
    assert other.get_cookie("refresh_token", path="/api/auth") is not None


def test_recovery_code_works_exactly_once(app, client, make_user):
    user = make_user(email="mfa-recovery@example.com")
    _secret, codes, _token = _enable_mfa(client, user)

    first_client = app.test_client()
    first_challenge = _login(first_client, user.email).get_json()["challenge_token"]
    first = first_client.post(
        "/api/auth/mfa/verify",
        json={"challenge_token": first_challenge, "code": codes[0]},
    )
    assert first.status_code == 200

    second_client = app.test_client()
    second_challenge = _login(second_client, user.email).get_json()["challenge_token"]
    second = second_client.post(
        "/api/auth/mfa/verify",
        json={"challenge_token": second_challenge, "code": codes[0]},
    )
    assert second.status_code == 401


def test_step_up_is_required_for_sensitive_mutations(client, make_user):
    from datetime import datetime, timedelta

    from backend.api.auth.session import issue_access_token

    user = make_user(email="mfa-stepup@example.com")
    secret, _codes, _token = _enable_mfa(client, user)

    # Mint a token whose second-factor proof is 30 minutes old.
    stale_token = issue_access_token(
        user, mfa_verified_at=datetime.utcnow() - timedelta(minutes=30)
    )

    blocked = client.post(
        "/api/auth/password/change",
        json={"current_password": PASSWORD, "new_password": "NewPass456"},
        headers=_bearer(stale_token),
    )
    assert blocked.status_code == 401
    assert blocked.get_json()["code"] == "mfa_step_up_required"

    stepped = client.post(
        "/api/auth/mfa/step-up",
        json={"code": totp(secret)},
        headers=_bearer(stale_token),
    )
    assert stepped.status_code == 200
    fresh_token = stepped.get_json()["access_token"]

    changed = client.post(
        "/api/auth/password/change",
        json={"current_password": PASSWORD, "new_password": "NewPass456"},
        headers=_bearer(fresh_token),
    )
    assert changed.status_code == 200


def test_refresh_keeps_the_mfa_proof(app, client, make_user):
    from flask_jwt_extended import decode_token

    user = make_user(email="mfa-refresh@example.com")
    secret, _codes, _token = _enable_mfa(client, user)

    browser = app.test_client()
    challenge = _login(browser, user.email).get_json()["challenge_token"]
    verified = browser.post(
        "/api/auth/mfa/verify",
        json={"challenge_token": challenge, "code": totp(secret)},
    )
    assert verified.status_code == 200

    refreshed = browser.post("/api/auth/refresh")
    assert refreshed.status_code == 200
    claims = decode_token(refreshed.get_json()["access_token"])
    assert claims.get("mfa_at")


def test_disable_requires_password_and_code(client, make_user):
    user = make_user(email="mfa-disable@example.com")
    secret, _codes, token = _enable_mfa(client, user)

    bad = client.post(
        "/api/auth/mfa/disable",
        json={"password": "WrongPass123", "code": totp(secret)},
        headers=_bearer(token),
    )
    assert bad.status_code == 401

    ok = client.post(
        "/api/auth/mfa/disable",
        json={"password": PASSWORD, "code": totp(secret)},
        headers=_bearer(token),
    )
    assert ok.status_code == 200
    assert UserMFA.query.filter_by(user_id=user.id).count() == 0
