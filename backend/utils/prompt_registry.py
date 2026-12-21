"""One place that knows which prompt is which version.

Prompts live as inline strings in their modules; what matters for evals and
audits is that a version is bumped whenever the text changes, and that a
recorded eval result can be traced to it. Modules declare their prompt at
import time, and the eval harness asks for the version instead of hard-coding
it, so a changed prompt can never silently reuse a cached result.
"""

_REGISTRY = {}


def register_prompt(prompt_id, version, description=""):
    """Declare a prompt's current version.

    Re-registering the same id with a different version is an error: it means
    two modules disagree about the same prompt, which would make eval results
    untraceable.
    """
    existing = _REGISTRY.get(prompt_id)
    if existing is not None and existing["version"] != version:
        raise ValueError(
            f"prompt {prompt_id!r} already registered as {existing['version']!r}"
        )
    _REGISTRY[prompt_id] = {"version": version, "description": description}


def prompt_version(prompt_id):
    try:
        return _REGISTRY[prompt_id]["version"]
    except KeyError:
        raise KeyError(f"unknown prompt: {prompt_id!r}") from None


def registry_payload():
    """Sorted copy for reports and the ops surface."""
    return {
        prompt_id: dict(entry) for prompt_id, entry in sorted(_REGISTRY.items())
    }
