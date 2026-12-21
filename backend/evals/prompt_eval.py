"""Offline prompt/quality regression harness.

A corpus is a JSON list of labeled cases. A subject turns one case into an
output: a prompt's parsed model reply, or a deterministic report such as the
CV scorer's. Running a corpus records each output with its latency, caches by
content hash so unchanged inputs are not re-run (prompt versions are part of
the key, so a changed prompt always misses), and checks the case's declared
expectations with code.

This is deliberately not a unit test. The same corpus runs against a real
model (manually, with a provider-backed subject) and against canned outputs
in CI, and the baseline gate answers "did this change make quality worse?",
not "is it perfect?".
"""

import hashlib
import json
import time

# Bump a subject's version whenever its prompt or parsing changes; the cache
# key includes it so stale outputs can never be reused across versions.
# Prompt subjects take their version from utils/prompt_registry instead.
PROMPT_VERSIONS = {
    "cv_scoring": "2026-12-19",
}


def content_hash(*parts):
    """Stable sha256 over the canonical JSON of the parts."""
    joined = json.dumps(parts, sort_keys=True, default=str)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


class RunCache:
    """In-memory output cache. Swap for Redis by keeping get/put."""

    def __init__(self):
        self._data = {}

    def get(self, key):
        return self._data.get(key)

    def put(self, key, value):
        self._data[key] = value


def _get_path(output, path):
    value = output
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def check_case(expect, output):
    """Failures for one case's declarative expectations.

    ``expect`` maps a dotted path to rules: ``equals``, ``min``, ``max``,
    ``contains`` and ``excludes`` (the last two for lists).
    """
    failures = []
    for path, rules in (expect or {}).items():
        value = _get_path(output, path)
        if "equals" in rules and value != rules["equals"]:
            failures.append(f"{path}: {value!r} != {rules['equals']!r}")
        if "min" in rules and (value is None or value < rules["min"]):
            failures.append(f"{path}: {value!r} < {rules['min']!r}")
        if "max" in rules and (value is None or value > rules["max"]):
            failures.append(f"{path}: {value!r} > {rules['max']!r}")
        if "contains" in rules:
            have = value or []
            missing = [item for item in rules["contains"] if item not in have]
            if missing:
                failures.append(f"{path}: missing {missing!r}")
        if "excludes" in rules:
            present = [item for item in rules["excludes"] if item in (value or [])]
            if present:
                failures.append(f"{path}: unexpected {present!r}")
    return failures


def summarize(results):
    """Aggregate one run: pass rate, latency and cache behaviour."""
    total = len(results)
    measured = [row["latency_ms"] for row in results if not row["cached"]]
    return {
        "cases": total,
        "passed": sum(1 for row in results if row["passed"]),
        "pass_rate": round(
            sum(1 for row in results if row["passed"]) / total, 3
        ) if total else 0.0,
        "cache_hits": sum(1 for row in results if row["cached"]),
        "over_budget": sum(1 for row in results if row["over_budget"]),
        "avg_latency_ms": round(sum(measured) / len(measured), 1) if measured else 0.0,
    }


def run_corpus(
    cases,
    subject,
    version="v1",
    cache=None,
    latency_budget_ms=None,
):
    """Run every case through ``subject`` and check its expectations.

    ``subject(case)`` returns the output to grade. It may call a model; the
    harness never does. Results include per-case failures so a regression
    names the case and the field, not just a falling percentage.
    """
    cache = cache if cache is not None else RunCache()
    results = []
    for case in cases:
        key = content_hash(version, case)
        cached = cache.get(key)
        started = time.perf_counter()
        if cached is not None:
            output = cached
            elapsed_ms = 0.0
        else:
            output = subject(case)
            elapsed_ms = (time.perf_counter() - started) * 1000
            cache.put(key, output)
        failures = check_case(case.get("expect") or {}, output)
        results.append({
            "id": case.get("id"),
            "passed": not failures,
            "failures": failures,
            "cached": cached is not None,
            "latency_ms": round(elapsed_ms, 1),
            "over_budget": bool(
                latency_budget_ms is not None and elapsed_ms > latency_budget_ms
            ),
            "output": output,
        })
    return {"version": version, "cases": results, "metrics": summarize(results)}


def compare_runs(baseline, candidate):
    """Baseline vs candidate: the gate is "nothing that passed now fails"."""
    baseline_passed = {
        row["id"] for row in baseline["cases"] if row["passed"]
    }
    candidate_passed = {
        row["id"] for row in candidate["cases"] if row["passed"]
    }
    regressed_ids = sorted(baseline_passed - candidate_passed)
    improved_ids = sorted(candidate_passed - baseline_passed)
    return {
        "baseline_pass_rate": baseline["metrics"]["pass_rate"],
        "candidate_pass_rate": candidate["metrics"]["pass_rate"],
        "delta_pass_rate": round(
            candidate["metrics"]["pass_rate"] - baseline["metrics"]["pass_rate"],
            3,
        ),
        "regressed_ids": regressed_ids,
        "improved_ids": improved_ids,
        "regressed": bool(regressed_ids),
    }
