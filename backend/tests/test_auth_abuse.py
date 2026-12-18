"""Auth abuse cases: CSRF origin checks, OTP lockout, refresh cookie flags."""

from flask import make_response

from backend.api.auth.session import set_refresh_cookie
from backend.utils.otp import check_otp, issue_otp

FOREIGN = {"Origin": "https://evil.example"}
ALLOWED = {"Origin": "http://localhost:3000"}


def _login(client, email, headers=None):
    return client.post(
        "/api/auth/login",
        json={"email": email, "password": "TestPass123"},
        headers=headers or {},
    )


# --- origin checks (CSRF hardening) ----------------------------------------


def test_login_rejects_foreign_origin(client, make_user):
    user = make_user(email="origin@example.com")
    resp = _login(client, user.email, FOREIGN)
    assert resp.status_code == 403
    assert resp.get_json()["code"] == "origin_not_allowed"


def test_login_accepts_configured_origin(client, make_user):
    user = make_user(email="origin@example.com")
    assert _login(client, user.email, ALLOWED).status_code == 200


def test_login_allows_missing_origin(client, make_user):
    # Non-browser clients (mobile, curl) send no Origin.
    user = make_user(email="origin@example.com")
    assert _login(client, user.email).status_code == 200


def test_refresh_rejects_foreign_origin(client):
    resp = client.post("/api/auth/refresh", headers=FOREIGN)
    assert resp.status_code == 403
    assert resp.get_json()["code"] == "origin_not_allowed"


def test_otp_verify_rejects_foreign_origin(client, make_user):
    user = make_user(verified=False)
    resp = client.post(
        "/api/auth/otp/verify",
        json={"email": user.email, "code": "123456"},
        headers=FOREIGN,
    )
    assert resp.status_code == 403


# --- OTP abuse --------------------------------------------------------------


def test_otp_locks_after_five_wrong_attempts(app, make_user):
    user = make_user(verified=False)
    code, err = issue_otp(user)
    assert err is None

    wrong = "000001" if code != "000001" else "000002"
    for _ in range(5):
        ok, why = check_otp(user, wrong)
        assert not ok
    ok, why = check_otp(user, code)
    assert not ok
    assert why == "locked"


def test_otp_resend_cooldown(app, make_user):
    user = make_user(verified=False)
    first, err = issue_otp(user)
    assert err is None
    second, err = issue_otp(user)
    assert second is None
    assert err.startswith("cooldown:")


def test_otp_is_bound_to_its_user(app, make_user):
    user_a = make_user(verified=False)
    user_b = make_user(verified=False)
    code, _ = issue_otp(user_a)
    ok, why = check_otp(user_b, code)
    assert not ok
    assert why == "no_code"


# --- refresh cookie flags ---------------------------------------------------


def test_refresh_cookie_flags_dev(app):
    with app.test_request_context("/"):
        resp = make_response("")
        set_refresh_cookie(resp, "raw-token")
        header = resp.headers.get("Set-Cookie")
    assert "HttpOnly" in header
    assert "SameSite=Lax" in header
    assert "Secure" not in header


def test_refresh_cookie_flags_prod_style(app, monkeypatch):
    monkeypatch.setitem(app.config, "REFRESH_COOKIE_SECURE", True)
    monkeypatch.setitem(app.config, "REFRESH_COOKIE_SAMESITE", "None")
    with app.test_request_context("/"):
        resp = make_response("")
        set_refresh_cookie(resp, "raw-token")
        header = resp.headers.get("Set-Cookie")
    assert "HttpOnly" in header
    assert "Secure" in header
    assert "SameSite=None" in header
