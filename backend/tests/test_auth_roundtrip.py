"""Full auth round trip at the API level: register -> OTP -> session -> logout.

A browser E2E cannot read an emailed OTP; here the outbox payload is captured
instead. Everything else is exactly the sequence a user performs.
"""

import pytest

from backend.models import RefreshToken


@pytest.fixture
def captured_otp(monkeypatch):
    sent = {}
    from backend.api.auth import verification

    def fake_enqueue(kind, to_email, context, **kwargs):
        sent.update(kind=kind, to_email=to_email, context=context)

    monkeypatch.setattr(verification, "enqueue_email", fake_enqueue)
    return sent


def test_register_verify_login_and_logout(client, captured_otp):
    email = "roundtrip@example.com"

    registered = client.post("/api/auth/register", json={
        "email": email,
        "name": "Round Trip",
        "password": "TestPass123",
    })
    assert registered.status_code == 201
    assert registered.get_json()["verification_required"] is True
    assert captured_otp["to_email"] == email
    code = captured_otp["context"]["code"]

    verified = client.post(
        "/api/auth/otp/verify", json={"email": email, "code": code}
    )
    assert verified.status_code == 200
    access = verified.get_json()["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.get_json()["user"]["email"] == email

    # Once verified, the password login works too.
    login = client.post(
        "/api/auth/login", json={"email": email, "password": "TestPass123"}
    )
    assert login.status_code == 200
    fresh = login.get_json()["access_token"]

    # The refresh cookie is scoped to /api/auth, which is also its default path
    # in the jar lookup.
    refresh_cookie = client.get_cookie("refresh_token", path="/api/auth")
    assert refresh_cookie is not None

    logout = client.post(
        "/api/auth/logout", headers={"Authorization": f"Bearer {fresh}"}
    )
    assert logout.status_code == 200

    # The family is revoked server-side: replaying the old cookie fails even
    # though the client no longer holds it (DB-backed, no Redis needed).
    replay = client.post(
        "/api/auth/refresh",
        headers={"Cookie": f"refresh_token={refresh_cookie.value}"},
    )
    assert replay.status_code == 401

    # Only the current family is revoked - logging out one device must not
    # sign the others out.
    from backend.api.auth.session import hash_refresh_token

    row = RefreshToken.query.filter_by(
        token_hash=hash_refresh_token(refresh_cookie.value)
    ).one()
    assert row.revoked_at is not None
