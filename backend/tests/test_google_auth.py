"""Google sign-in: ID-token verification and POST /api/auth/google.

The RSA keypair is generated per test, its public JWK is injected as the
"Google" JWKS, and tokens are signed locally - no network, no real Google.

Note: the database (app fixture) is the real test Postgres from conftest.
"""

import json
from datetime import datetime, timedelta

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from backend.utils import google_oidc

CLIENT_ID = "test-client-id.apps.googleusercontent.com"


@pytest.fixture
def google_key(monkeypatch):
    """A generated RSA key whose public JWK becomes Google's JWKS."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    jwk.update({"kid": "test-kid", "alg": "RS256", "use": "sig"})
    monkeypatch.setattr(google_oidc, "_fetch_jwks", lambda force=False: [jwk])
    google_oidc.reset_jwks_cache()
    return key


def _token(key, **overrides):
    now = datetime.utcnow()
    claims = {
        "iss": "https://accounts.google.com",
        "aud": CLIENT_ID,
        "sub": "google-sub-123",
        "email": "google.user@example.com",
        "email_verified": True,
        "name": "Google User",
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    claims.update(overrides)
    return jwt.encode(
        claims,
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ),
        algorithm="RS256",
        headers={"kid": "test-kid"},
    )


# --- verifier unit tests -----------------------------------------------------


def test_verify_valid_token(google_key):
    claims = google_oidc.verify_google_id_token(_token(google_key), CLIENT_ID)
    assert claims["sub"] == "google-sub-123"
    assert claims["email"] == "google.user@example.com"


def test_verify_rejects_expired(google_key):
    token = _token(google_key, exp=datetime.utcnow() - timedelta(minutes=1))
    with pytest.raises(ValueError):
        google_oidc.verify_google_id_token(token, CLIENT_ID)


def test_verify_rejects_wrong_audience(google_key):
    with pytest.raises(ValueError):
        google_oidc.verify_google_id_token(_token(google_key), "other-client-id")


def test_verify_rejects_unverified_email(google_key):
    with pytest.raises(ValueError):
        google_oidc.verify_google_id_token(
            _token(google_key, email_verified=False), CLIENT_ID
        )


def test_verify_rejects_bad_signature(google_key):
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    with pytest.raises(ValueError):
        google_oidc.verify_google_id_token(_token(other), CLIENT_ID)


# --- endpoint tests ---------------------------------------------------------


@pytest.fixture
def google_enabled(app, monkeypatch):
    monkeypatch.setitem(app.config, "GOOGLE_OAUTH_ENABLED", True)
    monkeypatch.setitem(app.config, "GOOGLE_CLIENT_ID", CLIENT_ID)


@pytest.fixture
def valid_claims(monkeypatch):
    """Patch the endpoint's verifier with fixed claims."""
    claims = {
        "sub": "google-sub-123",
        "email": "google.user@example.com",
        "email_verified": True,
        "name": "Google User",
    }
    from backend.api.auth import google as google_routes

    monkeypatch.setattr(
        google_routes, "verify_google_id_token", lambda credential, client_id: claims
    )
    return claims


def test_google_disabled(client):
    resp = client.post("/api/auth/google", json={"credential": "x"})
    assert resp.status_code == 404
    assert resp.get_json()["code"] == "google_disabled"


def test_google_requires_credential(client, google_enabled):
    resp = client.post("/api/auth/google", json={})
    assert resp.status_code == 400


def test_google_rejects_invalid_token(client, google_enabled, monkeypatch):
    from backend.api.auth import google as google_routes

    def _boom(credential, client_id):
        raise ValueError("bad token")

    monkeypatch.setattr(google_routes, "verify_google_id_token", _boom)
    resp = client.post("/api/auth/google", json={"credential": "forged"})
    assert resp.status_code == 401
    assert resp.get_json()["code"] == "google_auth_failed"


def test_google_creates_new_verified_user(client, google_enabled, valid_claims):
    from backend.models import AuthIdentity, User

    resp = client.post("/api/auth/google", json={"credential": "valid"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["access_token"]
    # The refresh cookie is scoped to /api/auth, so read it from the header
    # rather than the jar (whose default path is /).
    set_cookie = resp.headers.get("Set-Cookie", "")
    assert "refresh_token=" in set_cookie
    assert "HttpOnly" in set_cookie

    user = User.query.filter_by(email="google.user@example.com").first()
    assert user is not None
    assert user.email_verified is True
    assert user.role == "individual"
    assert user.is_superadmin is False
    assert user.password_hash is None
    assert user.profile_slug

    identity = AuthIdentity.query.filter_by(
        provider="google", provider_user_id="google-sub-123"
    ).first()
    assert identity is not None and identity.user_id == user.id


def test_google_logs_in_existing_identity(client, google_enabled, valid_claims, make_user):
    from backend.extensions import db
    from backend.models import AuthIdentity

    user = make_user(email="google.user@example.com", verified=True)
    db.session.add(
        AuthIdentity(
            provider="google", provider_user_id="google-sub-123", user_id=user.id
        )
    )
    db.session.commit()

    resp = client.post("/api/auth/google", json={"credential": "valid"})
    assert resp.status_code == 200
    assert resp.get_json()["user"]["id"] == user.id


def test_google_links_verified_existing_account(
    client, google_enabled, valid_claims, make_user
):
    from backend.models import AuthIdentity

    user = make_user(email="google.user@example.com", verified=True)
    resp = client.post("/api/auth/google", json={"credential": "valid"})
    assert resp.status_code == 200
    identity = AuthIdentity.query.filter_by(
        provider="google", provider_user_id="google-sub-123"
    ).first()
    assert identity is not None and identity.user_id == user.id


def test_google_refuses_to_take_over_unverified_account(
    client, google_enabled, valid_claims, make_user
):
    from backend.models import AuthIdentity

    make_user(email="google.user@example.com", verified=False)
    resp = client.post("/api/auth/google", json={"credential": "valid"})
    assert resp.status_code == 409
    assert resp.get_json()["code"] == "link_requires_login"
    assert AuthIdentity.query.count() == 0


def test_google_refuses_deleted_account(
    client, google_enabled, valid_claims, make_user
):
    user = make_user(email="google.user@example.com", verified=True)
    user.deleted_at = datetime.utcnow()
    from backend.extensions import db

    db.session.commit()

    resp = client.post("/api/auth/google", json={"credential": "valid"})
    assert resp.status_code == 410


# --- origin check (G6) ------------------------------------------------------


def test_google_rejects_foreign_origin(client):
    resp = client.post(
        "/api/auth/google",
        json={"credential": "x"},
        headers={"Origin": "https://evil.example"},
    )
    assert resp.status_code == 403
    assert resp.get_json()["code"] == "origin_not_allowed"


def test_google_accepts_configured_origin(client, google_enabled):
    resp = client.post(
        "/api/auth/google",
        json={"credential": "x"},
        headers={"Origin": "http://localhost:3000"},
    )
    # Origin is fine; the token is not.
    assert resp.status_code == 401


# --- linked accounts (G7) ----------------------------------------------------


def test_identities_require_auth(client):
    assert client.get("/api/auth/identities").status_code == 401


def test_identities_empty_for_password_user(client, auth_headers, make_user):
    user = make_user()
    resp = client.get("/api/auth/identities", headers=auth_headers(user))
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["identities"] == []
    assert body["has_password"] is True


def test_link_google_success(client, google_enabled, valid_claims, auth_headers, make_user):
    from backend.models import AuthIdentity

    user = make_user(email="google.user@example.com")
    resp = client.post(
        "/api/auth/google/link",
        json={"credential": "valid"},
        headers=auth_headers(user),
    )
    assert resp.status_code == 200
    identity = AuthIdentity.query.filter_by(
        provider="google", provider_user_id="google-sub-123"
    ).first()
    assert identity is not None and identity.user_id == user.id


def test_link_google_is_idempotent(
    client, google_enabled, valid_claims, auth_headers, make_user
):
    user = make_user(email="google.user@example.com")
    h = auth_headers(user)
    assert client.post("/api/auth/google/link", json={"credential": "v"}, headers=h).status_code == 200
    assert client.post("/api/auth/google/link", json={"credential": "v"}, headers=h).status_code == 200


def test_link_google_rejects_email_mismatch(
    client, google_enabled, valid_claims, auth_headers, make_user
):
    from backend.models import AuthIdentity

    user = make_user(email="someone.else@example.com")
    resp = client.post(
        "/api/auth/google/link",
        json={"credential": "valid"},
        headers=auth_headers(user),
    )
    assert resp.status_code == 409
    assert resp.get_json()["code"] == "google_email_mismatch"
    assert AuthIdentity.query.count() == 0


def test_link_google_rejects_identity_of_another_user(
    client, google_enabled, valid_claims, auth_headers, make_user
):
    from backend.extensions import db
    from backend.models import AuthIdentity

    owner = make_user(email="owner@example.com")
    db.session.add(
        AuthIdentity(
            provider="google",
            provider_user_id="google-sub-123",
            user_id=owner.id,
            email="google.user@example.com",
        )
    )
    db.session.commit()

    other = make_user(email="google.user@example.com")
    resp = client.post(
        "/api/auth/google/link",
        json={"credential": "valid"},
        headers=auth_headers(other),
    )
    assert resp.status_code == 409
    assert resp.get_json()["code"] == "google_already_linked"


def test_unlink_google_success(client, auth_headers, make_user):
    from backend.extensions import db
    from backend.models import AuthIdentity

    user = make_user()
    identity = AuthIdentity(
        provider="google", provider_user_id="sub-1", user_id=user.id
    )
    db.session.add(identity)
    db.session.commit()

    resp = client.delete("/api/auth/identities/google", headers=auth_headers(user))
    assert resp.status_code == 200
    assert AuthIdentity.query.count() == 0


def test_unlink_google_refuses_last_auth_method(client, auth_headers, make_user):
    from backend.extensions import db
    from backend.models import AuthIdentity

    user = make_user(password=None)  # Google-only account
    db.session.add(
        AuthIdentity(provider="google", provider_user_id="sub-2", user_id=user.id)
    )
    db.session.commit()

    resp = client.delete("/api/auth/identities/google", headers=auth_headers(user))
    assert resp.status_code == 400
    assert resp.get_json()["code"] == "last_auth_method"
