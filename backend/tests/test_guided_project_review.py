"""Guided-project review: criteria parsing, quote verification, scoring."""

from backend.utils.guided_project_review import (
    MAX_QUOTE_CHARS,
    apply_review,
    criteria_from_spec,
    normalize,
    quote_is_real,
)


def test_criteria_accept_both_shapes_and_collapse_duplicates():
    criteria = criteria_from_spec([
        "Tests pass",
        {"text": "tests PASS"},          # duplicate, case-insensitive
        {"criterion": "Documented"},
        {"text": "   "},                  # empty
        42,                               # not a criterion
        "",
    ])

    assert [c["text"] for c in criteria] == ["Tests pass", "Documented"]


def test_quote_must_be_in_the_submission_and_short():
    submission = "I added retries around the\nexternal call."

    assert quote_is_real("added retries around the external", submission)
    assert quote_is_real("  ADDED   retries  ", submission)
    assert not quote_is_real("", submission)
    assert not quote_is_real("deployed to kubernetes", submission)
    assert not quote_is_real("x" * (MAX_QUOTE_CHARS + 1), "x" * (MAX_QUOTE_CHARS + 1))


def test_normalize_folds_whitespace_and_case():
    assert normalize("  Hello\n\t World  ") == "hello world"
    assert normalize(None) == ""


def test_unverifiable_positive_verdicts_are_demoted_not_trusted():
    criteria = [{"text": "Handles errors"}, {"text": "Has tests"}, {"text": "Docs"}]
    reviews = [
        # Verified met.
        {"criterion_index": 1, "verdict": "met",
         "feedback": "good", "evidence_quote": "try/except around the call"},
        # Claims met but quotes text that is not there.
        {"criterion_index": 2, "verdict": "met",
         "feedback": "tests exist", "evidence_quote": "pytest covers 90%"},
        # Model never mentioned criterion 3.
    ]

    result = apply_review(criteria, reviews, "try/except around the call")

    assert result["criteria_total"] == 3
    assert result["criteria_met"] == 1
    assert result["criteria_not_met"] == 2
    assert result["score_percent"] == 33.3
    assert result["unsupported_claims"] == 1

    by_index = {f["criterion_index"]: f for f in result["findings"]}
    assert by_index[1]["quote_verified"] is True
    assert by_index[1]["evidence_quote"] == "try/except around the call"
    # The fabricated claim keeps its feedback but loses the verdict and quote.
    assert by_index[2]["verdict"] == "not_met"
    assert by_index[2]["quote_verified"] is False
    assert by_index[2]["evidence_quote"] is None
    assert by_index[3]["verdict"] == "not_met"
    # No verdict at all is also outside the vocabulary, so it is flagged.
    assert by_index[3]["unrecognised_verdict"] is True


def test_partial_credit_and_unrecognised_verdicts():
    criteria = [{"text": "A"}, {"text": "B"}]
    reviews = [
        {"criterion_index": 1, "verdict": "partially_met",
         "evidence_quote": "half done"},
        {"criterion_index": 2, "verdict": "excellent", "evidence_quote": "done"},
    ]

    result = apply_review(criteria, reviews, "half done and done")

    assert result["criteria_partially_met"] == 1
    assert result["criteria_not_met"] == 1
    assert result["score_percent"] == 25.0  # 0.5 of 2 criteria
    assert result["findings"][1]["unrecognised_verdict"] is True


def test_duplicate_indexes_use_the_first_answer():
    criteria = [{"text": "A"}]
    reviews = [
        {"criterion_index": 1, "verdict": "not_met", "evidence_quote": ""},
        {"criterion_index": 1, "verdict": "met", "evidence_quote": "done"},
    ]

    result = apply_review(criteria, reviews, "done")

    assert result["findings"][0]["verdict"] == "not_met"
    assert result["score_percent"] == 0.0


def test_no_criteria_scores_zero():
    result = apply_review([], [{"criterion_index": 1, "verdict": "met"}], "x")

    assert result["criteria_total"] == 0
    assert result["score_percent"] == 0.0
