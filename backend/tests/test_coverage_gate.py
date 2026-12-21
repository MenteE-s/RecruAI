"""Incremental coverage gate: diff parsing and changed-line judgement."""

from backend.utils.coverage_gate import (
    changed_lines_from_diff,
    evaluate,
    normalize_coverage_path,
)

# Shaped like `git diff --unified=0`: no context lines, only changed ranges.
DIFF = """diff --git a/backend/api/thing.py b/backend/api/thing.py
--- a/backend/api/thing.py
+++ b/backend/api/thing.py
@@ -1,0 +2,2 @@
+added one
+added two
@@ -10,1 +11,1 @@
-old
+changed
diff --git a/backend/tests/test_thing.py b/backend/tests/test_thing.py
--- a/backend/tests/test_thing.py
+++ b/backend/tests/test_thing.py
@@ -5,0 +6,2 @@
+test line
+another
"""


def test_diff_parses_changed_lines_and_skips_tests():
    changes = changed_lines_from_diff(DIFF)

    assert changes == {"backend/api/thing.py": {2, 3, 11}}


def test_windows_coverage_paths_map_to_repo_paths():
    assert normalize_coverage_path(
        r"D:\menteE\RecruAI\backend\api\thing.py"
    ) == "backend/api/thing.py"
    assert normalize_coverage_path("backend/api/thing.py") == "backend/api/thing.py"
    # A run started from backend/ emits paths relative to it.
    assert normalize_coverage_path("api/thing.py") == "backend/api/thing.py"


def _coverage(executed, missing):
    return {
        "files": {
            r"D:\repo\backend\api\thing.py": {
                "executed_lines": executed,
                "missing_lines": missing,
            }
        }
    }


def test_all_changed_lines_covered_passes():
    result = evaluate(_coverage([1, 2, 3], [4]), {"backend/api/thing.py": {1, 2}})

    assert result["passed"] is True
    assert result["percent"] == 100.0
    assert result["changed_lines"] == 2


def test_a_missing_changed_line_fails():
    result = evaluate(
        _coverage([1, 2], [3, 4]), {"backend/api/thing.py": {2, 3}}, minimum=80
    )

    assert result["passed"] is False
    assert result["percent"] == 50.0
    assert result["files"][0]["missing"] == [3]


def test_non_executable_lines_do_not_count():
    # Line 9 is not executable (blank/comment), so it cannot be judged.
    result = evaluate(_coverage([1], [2]), {"backend/api/thing.py": {9}}, minimum=80)

    assert result["changed_lines"] == 0
    assert result["percent"] == 100.0
    assert result["passed"] is True


def test_a_file_the_suite_never_imported_is_ignored():
    result = evaluate({"files": {}}, {"backend/api/new.py": {1, 2}})

    assert result["files"] == []
    assert result["passed"] is True
