"""C4: seed scripts must refuse to run in production."""

import pytest

from backend.utils.seed_guard import refuse_in_production


def test_refuses_when_production_flag_is_set(monkeypatch):
    monkeypatch.setenv("PRODUCTION", "1")
    monkeypatch.delenv("FLASK_ENV", raising=False)

    with pytest.raises(SystemExit) as exc:
        refuse_in_production()

    assert "production" in str(exc.value)


def test_refuses_when_flask_env_is_production(monkeypatch):
    monkeypatch.delenv("PRODUCTION", raising=False)
    monkeypatch.setenv("FLASK_ENV", "production")

    with pytest.raises(SystemExit):
        refuse_in_production()


def test_allows_development(monkeypatch):
    monkeypatch.delenv("PRODUCTION", raising=False)
    monkeypatch.delenv("FLASK_ENV", raising=False)

    refuse_in_production()  # does not raise
