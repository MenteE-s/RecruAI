"""Mock interview rules: the phase machine, question validation, scoring."""

from backend.utils.mock_interview import (
    PHASE_KEYS,
    apply_feedback,
    extract_questions,
    next_phase,
    question_is_valid,
    should_advance,
)


def test_phase_machine_never_skips_and_ends_after_closing():
    seen = []
    phase = PHASE_KEYS[0]
    while phase:
        seen.append(phase)
        phase = next_phase(phase)

    assert seen == list(PHASE_KEYS)
    assert next_phase("not-a-phase") == PHASE_KEYS[0]


def test_should_advance_respects_min_and_max_turns():
    # background: min 2, max 3
    assert should_advance("background", 1) is False
    assert should_advance("background", 2) is False
    assert should_advance("background", 3) is True
    # greeting: min 0, so it can end after the opening was asked
    assert should_advance("greeting", 0) is True
    assert should_advance("unknown-phase", 0) is True


def test_questions_are_validated_against_their_phase():
    assert question_is_valid({"text": "Design a REST API", "skill_slug": "rest-api"},
                             "technical")
    # A behavioural skill during the technical phase is rejected.
    assert not question_is_valid(
        {"text": "Tell me about a conflict", "skill_slug": "conflict"}, "technical"
    )
    # Declared phases must match exactly.
    assert not question_is_valid(
        {"text": "Q", "phase": "behavioural"}, "technical"
    )
    # Untagged is allowed only where the taxonomy cannot decide.
    assert question_is_valid({"text": "Any questions for us?"}, "questions")
    assert not question_is_valid({"text": "Untagged technical"}, "technical")
    # Too long or empty text never passes.
    assert not question_is_valid({"text": "x" * 301}, "questions")
    assert not question_is_valid({"text": ""}, "questions")


def test_extract_questions_drops_duplicates_mismatches_and_invalid():
    payload = {"questions": [
        {"text": "Design a REST API", "skill_slug": "rest-api"},
        {"text": "Design a REST API", "skill_slug": "rest-api"},  # duplicate
        {"text": "Tell me about a conflict", "skill_slug": "conflict"},  # wrong phase
        {"text": "Untagged technical"},  # no phase tag, not allowed here
        {"text": "What is a race condition?", "skill_slug": "concurrency"},  # unknown skill
        "not-a-dict",
    ]}

    out = extract_questions(payload, "technical", [])

    assert [q["text"] for q in out] == ["Design a REST API"]
    assert out[0]["phase"] == "technical"


def test_feedback_scores_are_clamped_and_quotes_verified():
    transcript = [
        {"role": "candidate", "content": "I used an index to speed up the query."}
    ]
    payload = {
        "scores": {"relevance": 150, "depth": -20, "clarity": "80", "evidence": "nope"},
        "strengths": [
            {"skill_slug": "sql", "note": "clear", "quote": "used an index"},
            {"skill_slug": "sql", "note": "fabricated", "quote": "I deployed Kubernetes"},
        ],
        "improvements": [
            {"note": "be specific", "quote": "speed up the query"},
        ],
    }

    result = apply_feedback(payload, transcript, ["sql"])

    assert result["scores"] == {
        "relevance": 100, "depth": 0, "clarity": 80, "evidence": 0,
    }
    assert result["overall_score"] == 45.0
    assert result["passed"] is False
    assert len(result["strengths"]) == 1
    assert result["strengths"][0]["quote"] == "used an index"
    assert len(result["improvements"]) == 1
    assert result["unverifiable_claims"] == 1
    assert result["skills_covered"] == ["sql"]


def test_a_strong_session_passes_the_mark():
    transcript = [{"role": "candidate", "content": "I measured it and cut latency 40%."}]
    payload = {
        "scores": {"relevance": 90, "depth": 90, "clarity": 90, "evidence": 90},
        "strengths": [
            {"note": "measured", "quote": "cut latency 40%"},
        ],
        "improvements": [],
    }

    result = apply_feedback(payload, transcript, [])

    assert result["overall_score"] == 90.0
    assert result["passed"] is True
