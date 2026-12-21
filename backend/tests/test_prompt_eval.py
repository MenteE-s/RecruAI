"""Prompt-eval harness: caching, versioning, budgets and regression gating."""

import json
import pathlib

from backend.evals.prompt_eval import (
    PROMPT_VERSIONS,
    RunCache,
    check_case,
    compare_runs,
    content_hash,
    run_corpus,
)
from backend.utils.cv_scoring import score_cv

CORPUS = json.loads(
    (
        pathlib.Path(__file__).resolve().parents[1]
        / "evals"
        / "corpora"
        / "cv_scoring.json"
    ).read_text(encoding="utf-8")
)

REVIEW_CORPUS = json.loads(
    (
        pathlib.Path(__file__).resolve().parents[1]
        / "evals"
        / "corpora"
        / "mock_review.json"
    ).read_text(encoding="utf-8")
)


def _subject(case):
    return score_cv(case["cv_text"], case.get("job_description"))


def test_labeled_cv_corpus_meets_its_expectations():
    run = run_corpus(CORPUS, _subject, version=PROMPT_VERSIONS["cv_scoring"])

    failures = {row["id"]: row["failures"] for row in run["cases"] if not row["passed"]}
    assert failures == {}
    assert run["metrics"]["pass_rate"] == 1.0


def test_unchanged_inputs_are_served_from_cache():
    cache = RunCache()

    first = run_corpus(CORPUS, _subject, version="v1", cache=cache)
    second = run_corpus(CORPUS, _subject, version="v1", cache=cache)

    assert first["metrics"]["cache_hits"] == 0
    assert second["metrics"]["cache_hits"] == len(CORPUS)
    assert all(row["latency_ms"] == 0 for row in second["cases"])


def test_a_new_prompt_version_misses_the_cache():
    cache = RunCache()
    run_corpus(CORPUS, _subject, version="v1", cache=cache)

    second = run_corpus(CORPUS, _subject, version="v2", cache=cache)

    assert second["metrics"]["cache_hits"] == 0


def test_latency_budget_flags_slow_cases(monkeypatch):
    from backend.evals import prompt_eval

    ticks = iter([0.0, 0.5, 0.5, 0.6])  # 500 ms then 100 ms
    monkeypatch.setattr(prompt_eval.time, "perf_counter", lambda: next(ticks))

    run = run_corpus(
        [{"id": "slow"}, {"id": "fast"}],
        lambda case: case["id"],
        latency_budget_ms=200,
    )

    assert [row["over_budget"] for row in run["cases"]] == [True, False]


def test_compare_runs_gates_on_lost_cases():
    cases = [
        {"id": "a", "expect": {"value": {"min": 1}}},
        {"id": "b", "expect": {"value": {"min": 1}}},
    ]
    baseline = run_corpus(cases, lambda case: {"value": 2})
    candidate = run_corpus(
        cases,
        lambda case: {"value": 2 if case["id"] == "a" else 0},
    )

    comparison = compare_runs(baseline, candidate)

    assert comparison["regressed"] is True
    assert comparison["regressed_ids"] == ["b"]
    assert comparison["delta_pass_rate"] == -0.5
    assert compare_runs(baseline, baseline)["regressed"] is False


def test_check_case_rules():
    output = {"a": {"b": 5}, "items": ["x", "y"]}

    assert check_case({"a.b": {"min": 5, "max": 5, "equals": 5}}, output) == []
    assert check_case({"items": {"contains": ["x"], "excludes": ["z"]}}, output) == []
    assert len(check_case({"a.b": {"max": 4}}, output)) == 1
    assert len(check_case({"items": {"contains": ["z"]}}, output)) == 1
    assert len(check_case({"missing.path": {"equals": 1}}, output)) == 1


def test_content_hash_is_canonical():
    assert content_hash({"b": 1, "a": 2}) == content_hash({"a": 2, "b": 1})
    assert content_hash("x") != content_hash("y")
    assert content_hash("v1", {"a": 1}) != content_hash("v2", {"a": 1})


def test_mock_review_corpus_passes_with_recorded_outputs():
    from backend.evals.subjects import mock_review_subject
    from backend.utils.prompt_registry import prompt_version

    run = run_corpus(
        REVIEW_CORPUS,
        mock_review_subject,
        version=prompt_version("mock_interview.feedback"),
    )

    failures = {row["id"]: row["failures"] for row in run["cases"] if not row["passed"]}
    assert failures == {}
    assert run["metrics"]["pass_rate"] == 1.0


def test_the_review_subject_uses_the_live_generator_when_given_one():
    from backend.evals.subjects import mock_review_subject

    case = REVIEW_CORPUS[0]
    recorded = mock_review_subject(case)
    live = mock_review_subject(
        case, generate=lambda prompt: json.dumps(case["model_output"])
    )

    assert live == recorded
    # The prompt really is built from the transcript (not just the output).
    seen = {}
    mock_review_subject(
        case, generate=lambda prompt: seen.setdefault("prompt", prompt) or "{}"
    )
    assert "UNTRUSTED_DATA_BEGIN" in seen["prompt"]
