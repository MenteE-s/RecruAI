"""Auth metrics: daily counters, threshold breaches and the ops endpoint."""

import pytest

from backend.utils import auth_metrics

fakeredis = pytest.importorskip("fakeredis")


@pytest.fixture(autouse=True)
def _clean_counters(app):
    auth_metrics._memory.clear()
    app.extensions.pop("redis_client", None)
    yield
    auth_metrics._memory.clear()
    app.extensions.pop("redis_client", None)


def test_counts_and_reasons_aggregate():
    auth_metrics.increment("login_failed", "invalid_password")
    auth_metrics.increment("login_failed", "invalid_password")
    auth_metrics.increment("login_failed", "unknown_user")
    auth_metrics.increment("otp_sent")

    counts = auth_metrics.snapshot()

    assert counts["login_failed:invalid_password"] == 2
    assert counts["login_failed:unknown_user"] == 1
    assert counts["otp_sent"] == 1


def test_breaches_aggregate_reason_variants():
    limit = auth_metrics.ALERT_THRESHOLDS["login_failed"]
    for _ in range(limit - 1):
        auth_metrics.increment("login_failed", "invalid_password")
    auth_metrics.increment("login_failed", "unknown_user")

    assert auth_metrics.breaches() == {"login_failed": limit}


def test_counters_use_redis_when_available(app):
    app.extensions["redis_client"] = fakeredis.FakeStrictRedis()

    auth_metrics.increment("otp_sent")
    auth_metrics.increment("otp_sent")

    assert auth_metrics.snapshot()["otp_sent"] == 2
    # The Redis path does not also write to memory.
    assert auth_metrics._memory == {}


def test_a_failed_login_is_counted(client, make_user):
    user = make_user(email="metric@example.com")

    response = client.post(
        "/api/auth/login", json={"email": user.email, "password": "WrongPass123"}
    )

    assert response.status_code == 401
    assert auth_metrics.snapshot().get("login_failed:invalid_password") == 1


def test_the_endpoint_requires_the_ops_token(client):
    denied = client.get("/api/health/auth-metrics")
    assert denied.status_code == 403
    assert denied.get_json()["code"] == "ops_token_required"

    allowed = client.get(
        "/api/health/auth-metrics", headers={"X-Ops-Token": "test-ops-token"}
    )
    assert allowed.status_code == 200
    body = allowed.get_json()
    assert body["counters"] == {}
    assert body["alert"] is False
    assert "login_failed" in body["thresholds"]
