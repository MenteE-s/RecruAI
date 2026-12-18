"""The matching eval harness: known-value ranking metrics."""

import pytest

from backend.recommendations.evaluation import (
    dcg,
    evaluate_runs,
    ndcg,
    reciprocal_rank,
)


def test_perfect_ordering_scores_one():
    grades = [2, 1, 0, 0]
    assert ndcg(grades) == pytest.approx(1.0)


def test_reversed_ordering_scores_lower():
    ideal = ndcg([2, 1, 0])
    reversed_order = ndcg([0, 1, 2])

    assert ideal == pytest.approx(1.0)
    assert 0.0 < reversed_order < ideal


def test_no_relevant_results_scores_zero():
    assert ndcg([0, 0, 0]) == 0.0
    assert reciprocal_rank([0, 0, 0]) == 0.0


def test_reciprocal_rank_is_one_over_first_relevant_position():
    assert reciprocal_rank([0, 0, 1]) == pytest.approx(1 / 3)
    assert reciprocal_rank([2, 0, 0]) == pytest.approx(1.0)


def test_k_truncates_the_metric():
    # The only good result sits below the cutoff.
    assert dcg([0, 0, 2], k=2) == 0.0
    assert ndcg([0, 0, 2], k=2) == 0.0


def test_evaluate_runs_averages_and_reports_the_count():
    metrics = evaluate_runs([[2, 1, 0], [0, 1, 0]])

    assert metrics["runs"] == 2
    assert metrics["mrr"] == pytest.approx((1.0 + 0.5) / 2)
    assert 0.0 < metrics["ndcg_at_k"] <= 1.0


def test_a_matching_change_must_beat_the_baseline():
    baseline = evaluate_runs([[0, 1, 2], [0, 1, 0]])
    improved = evaluate_runs([[2, 1, 0], [1, 0, 0]])

    assert improved["ndcg_at_k"] > baseline["ndcg_at_k"]
    assert improved["mrr"] > baseline["mrr"]
