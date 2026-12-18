"""A7: security alert emails are burst-deduplicated and never break auth."""

import pytest

from backend.models import OutboxEvent
from backend.utils import security_alerts
from backend.utils.outbox import TYPE_EMAIL_SEND

fakeredis = pytest.importorskip("fakeredis")


def test_failed_login_alert_is_sent_once_per_burst(app, make_user, monkeypatch):
    monkeypatch.setitem(app.extensions, "redis_client", fakeredis.FakeStrictRedis())
    monkeypatch.setitem(app.config, "REDIS_ENABLED", True)
    user = make_user(email="alert@example.com")

    results = [
        security_alerts.maybe_alert("failed_login", user, "203.0.113.5")
        for _ in range(7)
    ]

    # Exactly the fifth event in the window sends; the rest are silent.
    assert results == [False, False, False, False, True, False, False]
    events = OutboxEvent.query.filter_by(type=TYPE_EMAIL_SEND).all()
    assert len(events) == 1
    assert events[0].payload["kind"] == "security_alert"
    assert events[0].payload["to_email"] == user.email
    assert events[0].payload["context"]["ip_address"] == "203.0.113.5"
    assert "failed sign-in" in events[0].payload["context"]["reason"]


def test_no_alert_without_redis(app, make_user, monkeypatch):
    monkeypatch.setitem(app.extensions, "redis_client", None)
    monkeypatch.setitem(app.config, "REDIS_ENABLED", True)
    user = make_user(email="no-redis@example.com")

    assert all(
        security_alerts.maybe_alert("failed_login", user) is False
        for _ in range(10)
    )
    assert OutboxEvent.query.filter_by(type=TYPE_EMAIL_SEND).count() == 0


def test_unknown_kind_never_alerts(app, make_user, monkeypatch):
    monkeypatch.setitem(app.extensions, "redis_client", fakeredis.FakeStrictRedis())
    user = make_user(email="unknown-kind@example.com")

    assert security_alerts.maybe_alert("not-a-kind", user) is False


def test_security_alert_email_dispatches(app, monkeypatch):
    from backend import outbox_dispatch
    from backend.utils import email_service

    calls = []

    def fake_send(to_email, name, reason, ip_address=""):
        calls.append((to_email, name, reason, ip_address))
        return True, None

    monkeypatch.setattr(email_service, "send_security_alert_email", fake_send)

    outbox_dispatch._send_email({
        "kind": "security_alert",
        "to_email": "owner@example.com",
        "context": {
            "name": "Sania",
            "reason": "Suspicious activity.",
            "ip_address": "203.0.113.5",
        },
    })

    assert calls == [
        ("owner@example.com", "Sania", "Suspicious activity.", "203.0.113.5")
    ]
