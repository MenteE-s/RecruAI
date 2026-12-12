from backend.utils.security import escape_like


def test_escape_like_escapes_wildcards():
    assert escape_like("100%") == "100\\%"
    assert escape_like("a_b") == "a\\_b"
    assert escape_like("c\\d") == "c\\\\d"


def test_escape_like_handles_empty_input():
    assert escape_like("") == ""
    assert escape_like(None) == ""


def test_escape_like_keeps_plain_text():
    assert escape_like("backend engineer") == "backend engineer"
