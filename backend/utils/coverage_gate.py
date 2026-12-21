"""Incremental coverage gate: the changed lines must be covered.

A global coverage number is a vanity metric - a 50% total says nothing about
whether the lines just written are tested, and a large legacy module drags it
down no matter how good new code is. This gate intersects the coverage JSON
that ``pytest --cov`` already produces with the lines changed against a base
ref, and fails when less than ``--min`` percent of the changed executable
lines were executed.

Usage, from the repo root after a full run::

    cd backend && pytest tests --cov=backend --cov-report=json:cov.json && cd ..
    python backend/utils/coverage_gate.py --coverage backend/cov.json --base origin/underdev

The module has no package imports, so it runs as a plain script without
booting the application.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

DEFAULT_MINIMUM = 80.0

# Test code and migrations are either covered by definition or one-shot.
EXCLUDED_PREFIXES = ("backend/tests/", "backend/migrations/")


def normalize_coverage_path(raw):
    """Map a coverage JSON key to a repo-relative, forward-slash path.

    coverage.py emits paths relative to where it ran: absolute (with
    backslashes on Windows) when the source spans directories, or relative to
    ``backend/`` for a run started there. git always emits repo-relative ones.
    """
    path = str(raw or "").replace("\\", "/")
    marker = "/backend/"
    if marker in path:
        return "backend/" + path.split(marker, 1)[1]
    if path.startswith("backend/"):
        return path
    index = path.find("backend/")
    if index >= 0:
        return path[index:]
    if path.startswith("./"):
        path = path[2:]
    return "backend/" + path.lstrip("/")


def changed_lines_from_diff(diff_text):
    """{path: set(added line numbers)} from a zero-context unified diff."""
    changes = {}
    current = None
    for line in (diff_text or "").splitlines():
        if line.startswith("+++ b/"):
            current = line[len("+++ b/"):]
            changes.setdefault(current, set())
        elif line.startswith("@@") and current:
            # @@ -old,count +new,count @@
            target = line.split("+", 1)[1].split(" ", 1)[0]
            start, _, count = target.partition(",")
            start, count = int(start), int(count or 1)
            if count:
                changes[current].update(range(start, start + count))
    return {
        path: lines
        for path, lines in changes.items()
        if lines and not path.startswith(EXCLUDED_PREFIXES)
    }


def changed_lines(base, cwd="."):
    """Run git and parse the diff of backend code against ``base``."""
    result = subprocess.run(
        ["git", "diff", "--unified=0", base, "--", "backend"],
        cwd=cwd,
        capture_output=True,
        text=True,
        # git emits UTF-8; the Windows locale codec chokes on it.
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    return changed_lines_from_diff(result.stdout)


def evaluate(coverage, changes, minimum=DEFAULT_MINIMUM):
    """Judge changed executable lines against a parsed coverage JSON report."""
    files = coverage.get("files", {})
    normalized = {normalize_coverage_path(key): value for key, value in files.items()}

    rows = []
    for path, lines in sorted(changes.items()):
        report = normalized.get(path)
        if not report:
            continue  # not imported by the suite: nothing measured here
        executed = set(report.get("executed_lines") or ())
        executable = executed | set(report.get("missing_lines") or ())
        touched = set(lines) & executable
        if not touched:
            continue
        covered = touched & executed
        rows.append({
            "file": path,
            "changed": len(touched),
            "covered": len(covered),
            "percent": round(100 * len(covered) / len(touched), 1),
            "missing": sorted(touched - executed),
        })

    total = sum(row["changed"] for row in rows)
    covered = sum(row["covered"] for row in rows)
    percent = round(100 * covered / total, 1) if total else 100.0
    return {
        "percent": percent,
        "minimum": minimum,
        "passed": percent >= minimum,
        "changed_lines": total,
        "covered_lines": covered,
        "files": rows,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Incremental coverage gate")
    parser.add_argument("--coverage", default="cov.json")
    parser.add_argument("--base", default="origin/underdev")
    parser.add_argument("--min", type=float, default=DEFAULT_MINIMUM, dest="minimum")
    parser.add_argument("--json", action="store_true", help="machine-readable result")
    args = parser.parse_args(argv)

    coverage = json.loads(Path(args.coverage).read_text(encoding="utf-8"))
    result = evaluate(
        coverage, changed_lines(args.base), minimum=args.minimum
    )

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(
            f"changed-line coverage: {result['percent']}% "
            f"({result['covered_lines']}/{result['changed_lines']} lines, "
            f"minimum {result['minimum']}%)"
        )
        for row in result["files"]:
            if row["percent"] < result["minimum"]:
                print(
                    f"  {row['file']}: {row['percent']}% "
                    f"(missing {row['missing']})"
                )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
