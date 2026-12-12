"""Breached-password screening (HIBP k-anonymity) and its wiring."""

import hashlib

from backend.utils import password_breach


class FakeResponse:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass


def _suffix(password):
    digest = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    return digest[:5], digest[5:]


def test_known_breach_detected_and_prefix_only_leaves(monkeypatch):
    password = "correct horse battery staple"
    prefix, suffix = _suffix(password)
    sent = {}

    def fake_get(url, timeout=None):
        sent["url"] = url
        return FakeResponse(f"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA:1\r\n{suffix}:42")

    monkeypatch.setattr(password_breach.requests, "get", fake_get)
    assert password_breach.is_password_breached(password) is True
    assert prefix in sent["url"]
    assert password not in sent["url"]  # k-anonymity: only the prefix is sent


def test_clean_password_not_flagged(monkeypatch):
    password = "a-very-unique-password-987"
    monkeypatch.setattr(
        password_breach.requests,
        "get",
        lambda url, timeout=None: FakeResponse("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA:1"),
    )
    assert password_breach.is_password_breached(password) is False


def test_network_failure_fails_open(monkeypatch):
    def boom(url, timeout=None):
        raise password_breach.requests.RequestException("down")

    monkeypatch.setattr(password_breach.requests, "get", boom)
    assert password_breach.is_password_breached("whatever") is False


# --- wiring -----------------------------------------------------------------


def test_registration_rejects_breached_password(client, app, monkeypatch):
    from backend.models import User

    monkeypatch.setitem(app.config, "PASSWORD_BREACH_CHECK_ENABLED", True)
    monkeypatch.setattr(
        password_breach, "is_password_breached", lambda pw: True
    )

    resp = client.post(
        "/api/auth/register",
        json={
            "email": "breached@example.com",
            "password": "Str0ng!Passw0rd",
            "name": "Breached",
        },
    )
    assert resp.status_code == 400
    assert "data breach" in resp.get_json()["error"]
    assert User.query.filter_by(email="breached@example.com").first() is None


def test_password_change_rejects_breached_password(
    client, app, auth_headers, make_user, monkeypatch
):
    user = make_user(password="OldPass123")
    monkeypatch.setitem(app.config, "PASSWORD_BREACH_CHECK_ENABLED", True)
    monkeypatch.setattr(password_breach, "is_password_breached", lambda pw: True)

    resp = client.post(
        "/api/auth/password/change",
        json={"current_password": "OldPass123", "new_password": "NewPass123"},
        headers=auth_headers(user),
    )
    assert resp.status_code == 400
    assert user.check_password("OldPass123")  # unchanged
