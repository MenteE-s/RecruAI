"""Client crash reports are logged, capped, and never stored."""

import logging


def test_client_error_returns_204_with_no_body(client, caplog):
    with caplog.at_level(logging.ERROR):
        response = client.post(
            "/api/client-errors",
            json={
                "message": "boom",
                "stack": "s" * 10000,
                "componentStack": "c" * 5000,
                "path": "/feed",
            },
        )

    assert response.status_code == 204
    assert response.get_data(as_text=True) == ""
    assert "client_error" in caplog.text
    # The oversized stack was clipped, not logged whole.
    assert "s" * 5000 not in caplog.text


def test_client_error_ignores_non_object_payloads(client):
    response = client.post("/api/client-errors", json=["boom"])

    assert response.status_code == 204
