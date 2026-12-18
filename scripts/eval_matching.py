"""Compare two labeled matching runs (baseline vs candidate).

Each input file is JSON:
    {"runs": [
        {"results": [12, 5, 7], "relevant": [5], "weak": [7]},
        ...
    ]}

Usage:
    python scripts/eval_matching.py baseline.json candidate.json [--k 10]

Exit code 1 when the candidate's nDCG@k is below the baseline's, so it can gate
a matching change in CI or by hand.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.recommendations.evaluation import compare_labeled_runs  # noqa: E402


def _load(path):
    with open(path, encoding="utf-8") as handle:
        payload = json.load(handle)
    return payload.get("runs", [])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", help="labeled runs from the current behaviour")
    parser.add_argument("candidate", help="labeled runs from the proposed change")
    parser.add_argument("--k", type=int, default=10, help="cutoff (default 10)")
    args = parser.parse_args(argv)

    comparison = compare_labeled_runs(
        _load(args.baseline), _load(args.candidate), k=args.k
    )
    print(json.dumps(comparison, indent=2))
    return 1 if comparison["regressed"] else 0


if __name__ == "__main__":
    sys.exit(main())
