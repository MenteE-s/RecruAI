"""Prompt registry: versions are declared once and never silently diverge."""

import pytest

from backend.utils.prompt_registry import (
    prompt_version,
    register_prompt,
    registry_payload,
)


def test_registration_is_idempotent_and_conflicts_are_rejected():
    register_prompt("test.prompt", "v1", "unit")
    register_prompt("test.prompt", "v1", "unit again")  # same version: fine

    with pytest.raises(ValueError):
        register_prompt("test.prompt", "v2")

    assert prompt_version("test.prompt") == "v1"
    with pytest.raises(KeyError):
        prompt_version("test.prompt.not.registered")


def test_product_prompts_are_registered():
    # Importing the modules is what declares them.
    import backend.api.interviews.analysis  # noqa: F401
    import backend.mentorship.generator  # noqa: F401
    import backend.utils.guided_project_review  # noqa: F401
    import backend.utils.mock_interview  # noqa: F401

    payload = registry_payload()

    for prompt_id in (
        "interview.analysis",
        "mentorship.plan",
        "mentorship.target_skills",
        "guided_project.review",
        "mock_interview.feedback",
    ):
        assert prompt_id in payload
        assert payload[prompt_id]["version"]
