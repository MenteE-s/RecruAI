"""Offline ranking metrics for matching changes.

A labeled run is the ordered list of relevance grades the matcher returned
(2 = strong match, 1 = plausible, 0 = irrelevant). Compare a change against
the current behaviour on the same labeled pairs before shipping it: nDCG says
whether the good results moved up, MRR says how early the first one appears.

Pure functions, no DB/embeddings: the harness is useful even while the
embedding pipeline changes underneath it.
"""

import math


def dcg(grades, k: int = None) -> float:
    """Discounted cumulative gain with exponential relevance."""
    values = list(grades)
    if k is not None:
        values = values[:k]
    return sum(
        (2 ** grade - 1) / math.log2(index + 2)
        for index, grade in enumerate(values)
    )


def ndcg(grades, k: int = None) -> float:
    """Normalized DCG: 1.0 for the ideal ordering, 0.0 with no relevant hit."""
    values = list(grades)
    if not any(values):
        return 0.0
    ideal = dcg(sorted(values, reverse=True), k)
    return dcg(values, k) / ideal if ideal else 0.0


def reciprocal_rank(grades) -> float:
    """1 / position of the first relevant result, or 0.0 if none."""
    for index, grade in enumerate(grades):
        if grade > 0:
            return 1.0 / (index + 1)
    return 0.0


def evaluate_runs(runs, k: int = 10) -> dict:
    """Aggregate a list of ordered relevance runs into headline metrics."""
    usable = [list(run) for run in runs if run]
    if not usable:
        return {"runs": 0, "ndcg_at_k": 0.0, "mrr": 0.0}
    return {
        "runs": len(usable),
        "ndcg_at_k": sum(ndcg(run, k) for run in usable) / len(usable),
        "mrr": sum(reciprocal_rank(run) for run in usable) / len(usable),
    }


def grades_from_matches(match_ids, relevant_ids, weak_ids=()) -> list:
    """Grade an ordered match list against labels: 2 relevant, 1 weak, 0 other."""
    relevant = set(relevant_ids or ())
    weak = set(weak_ids or ())
    return [
        2 if match_id in relevant else 1 if match_id in weak else 0
        for match_id in (match_ids or [])
    ]


def evaluate_labeled_runs(runs, k: int = 10) -> dict:
    """Metrics for runs shaped {"results": [ids], "relevant": [ids], "weak": [ids]}."""
    graded = [
        grades_from_matches(
            run.get("results") or [],
            run.get("relevant") or [],
            run.get("weak") or [],
        )
        for run in runs or []
    ]
    return evaluate_runs(graded, k)


def compare_labeled_runs(baseline_runs, candidate_runs, k: int = 10) -> dict:
    """Baseline vs candidate on the same labeled pairs; `regressed` is the gate."""
    baseline = evaluate_labeled_runs(baseline_runs, k)
    candidate = evaluate_labeled_runs(candidate_runs, k)
    return {
        "baseline": baseline,
        "candidate": candidate,
        "delta_ndcg_at_k": candidate["ndcg_at_k"] - baseline["ndcg_at_k"],
        "delta_mrr": candidate["mrr"] - baseline["mrr"],
        "regressed": candidate["ndcg_at_k"] < baseline["ndcg_at_k"],
    }
