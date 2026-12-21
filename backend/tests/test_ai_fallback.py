"""Provider fallback: a dead primary is skipped, the budget settles once."""

import pytest

from backend.ai_providers import BudgetedLLMProvider, _provider_name


class BrokenLLMProvider:
    model = "broken-1"

    def chat(self, messages, params=None):
        raise RuntimeError("provider down")


class WorkingLLMProvider:
    model = "working-2"

    def __init__(self):
        self.calls = 0

    def chat(self, messages, params=None):
        self.calls += 1
        return "answer"

    def get_last_token_usage(self):
        return 7


def _context(record):
    return {
        "account": object(),
        "attribution_user": None,
        "reservation": {"reserved": 5},
        "params": {"max_tokens": 5},
        "estimate": 5,
        "finalize_budget": (
            lambda account, user, reservation, actual, provider, model, op:
            record.update(provider=provider, model=model, actual=actual, op=op)
        ),
        "release_budget": (
            lambda account, reservation: record.update(released=True)
        ),
    }


def test_a_dead_primary_falls_back_and_settles_with_the_real_provider():
    fallback = WorkingLLMProvider()
    wrapper = BudgetedLLMProvider(BrokenLLMProvider(), fallbacks=[fallback])
    record = {}

    text = wrapper._dispatch(lambda p: p.chat([]), _context(record), "mock_review")

    assert text == "answer"
    assert fallback.calls == 1
    assert record["provider"] == _provider_name(fallback)
    assert record["model"] == "working-2"
    assert record["actual"] == 7
    assert record["op"] == "mock_review"
    assert "released" not in record  # the reservation is settled, not dropped
    assert wrapper.get_last_token_usage() == 7


def test_all_providers_failing_releases_the_budget_and_raises():
    wrapper = BudgetedLLMProvider(
        BrokenLLMProvider(), fallbacks=[BrokenLLMProvider()]
    )
    record = {}

    with pytest.raises(RuntimeError, match="provider down"):
        wrapper._dispatch(lambda p: p.chat([]), _context(record), "op")

    assert record.get("released") is True


def test_manager_lists_only_other_configured_providers(app, monkeypatch):
    from backend import ai_providers

    created = []

    class FakeOpenAI:
        def __init__(self, **kwargs):
            created.append("openai")

    class FakeGroq:
        def __init__(self, **kwargs):
            created.append("groq")

    monkeypatch.setattr(ai_providers, "OpenAILLMProvider", FakeOpenAI)
    monkeypatch.setattr(ai_providers, "GroqLLMProvider", FakeGroq)
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai")
    monkeypatch.setenv("GROQ_API_KEY", "test-groq")
    # A provider is only built when it has both a key and a model; without this
    # the test passes only on machines whose .env defines one (and fails in CI).
    monkeypatch.setenv("AI_MODEL", "test-model")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    manager = ai_providers.AIProviderManager()
    fallbacks = manager._create_fallback_llm_providers("groq")

    assert created == ["openai"]
    assert len(fallbacks) == 1
    assert manager._create_fallback_llm_providers("openai")[0:1]
