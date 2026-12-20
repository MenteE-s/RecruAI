"""Model-backed subjects for the prompt eval harness.

A subject turns one corpus case into the value its expectations grade. The
model call is injected, so CI replays recorded outputs while a human can rerun
the same corpus against the real provider.
"""

from ..mock_interview.generator import extract_json
from ..utils.mock_interview import apply_feedback, build_feedback_prompt


def mock_review_subject(case, generate=None):
    """Score one practice transcript and validate the model's feedback.

    ``generate(prompt) -> str`` is the model call. Without it the corpus's
    recorded ``model_output`` is replayed, which keeps the eval hermetic while
    still exercising the prompt build and every validator.
    """
    prompt = build_feedback_prompt(case["transcript"], case.get("skills") or [])
    if generate is None:
        payload = case.get("model_output") or {}
    else:
        payload = extract_json(generate(prompt)) or {}
    if not isinstance(payload, dict):
        payload = {}
    return apply_feedback(payload, case["transcript"], case.get("skills") or [])
