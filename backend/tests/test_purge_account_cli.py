"""The destructive purge CLI must resolve accounts exactly, never by wildcard.

`User.email.ilike(identifier)` meant `purge-account "victim%@example.com"`
matched the first account satisfying the pattern. For a hard-delete command
that is the wrong failure mode: a typo must be "not found", not a deletion.
"""


def test_purge_account_cli_does_not_wildcard_match(app, make_user):
    make_user(email="victim@example.com")

    runner = app.test_cli_runner()
    result = runner.invoke(args=["purge-account", "victim%@example.com"])

    assert result.exit_code != 0
    assert "account not found" in result.output
