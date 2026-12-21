"""Email change: the OTP goes to the NEW address first, and only then applies.

A brief session hijack must not be able to reassign the account, so the
request needs the current password and the change needs a code delivered to
the new address. The old address is notified afterwards.
"""

from backend.extensions import db
from backend.models import EmailOtp, OutboxEvent, User
from backend.utils.otp import issue_otp
from backend.utils.outbox import EMAIL_CHANGE_NOTICE, EMAIL_CHANGE_OTP


def _request(client, headers, password="TestPass123", new_email="new@example.com"):
    return client.post(
        "/api/auth/email/change-request",
        json={"current_password": password, "new_email": new_email},
        headers=headers,
    )


def _verify(client, headers, new_email, code):
    return client.post(
        "/api/auth/email/change-verify",
        json={"new_email": new_email, "code": code},
        headers=headers,
    )


def _queued(kind):
    return [
        event
        for event in OutboxEvent.query.all()
        if (event.payload or {}).get("kind") == kind
    ]


def test_change_requires_auth_and_the_current_password(
    client, auth_headers, make_user
):
    user = make_user()
    headers = auth_headers(user)

    assert client.post(
        "/api/auth/email/change-request", json={"new_email": "n@example.com"}
    ).status_code == 401

    missing = client.post(
        "/api/auth/email/change-request",
        json={"new_email": "n@example.com"},
        headers=headers,
    )
    assert missing.status_code == 400

    wrong = _request(client, headers, password="WrongPass123")
    assert wrong.status_code == 401
    assert db.session.get(User, user.id).email == user.email
    assert EmailOtp.query.filter_by(user_id=user.id, purpose="change_email").count() == 0


def test_change_rejects_bad_same_and_taken_addresses(
    client, auth_headers, make_user
):
    user = make_user(email="me@example.com")
    other = make_user(email="taken@example.com")
    headers = auth_headers(user)

    assert _request(client, headers, new_email="not-an-email").status_code == 400
    assert _request(client, headers, new_email=user.email).status_code == 400
    assert _request(client, headers, new_email=other.email).status_code == 400


def test_code_goes_to_the_new_address_before_anything_changes(
    client, auth_headers, make_user
):
    user = make_user(email="old@example.com")
    resp = _request(client, auth_headers(user), new_email="new@example.com")

    assert resp.status_code == 200
    # The account is untouched until the code is verified.
    assert db.session.get(User, user.id).email == "old@example.com"

    otp = EmailOtp.query.filter_by(user_id=user.id, purpose="change_email").one()
    assert otp.meta == "new@example.com"

    queued = _queued(EMAIL_CHANGE_OTP)
    assert [e.payload["to_email"] for e in queued] == ["new@example.com"]
    assert all(
        (event.payload or {}).get("to_email") != "old@example.com"
        for event in OutboxEvent.query.all()
    )


def test_verifying_the_code_applies_the_change_and_notifies_the_old_address(
    client, auth_headers, make_user
):
    user = make_user(email="old@example.com")
    headers = auth_headers(user)
    code, err = issue_otp(user, purpose="change_email", meta="new@example.com")
    assert err is None

    resp = _verify(client, headers, "new@example.com", code)

    assert resp.status_code == 200
    db.session.expire_all()
    changed = db.session.get(User, user.id)
    assert changed.email == "new@example.com"
    assert changed.email_verified is True

    notice = _queued(EMAIL_CHANGE_NOTICE)
    assert [e.payload["to_email"] for e in notice] == ["old@example.com"]
    assert notice[0].payload["context"]["new_email"] == "new@example.com"


def test_a_wrong_or_mismatched_code_changes_nothing(client, auth_headers, make_user):
    user = make_user(email="old@example.com")
    headers = auth_headers(user)
    code, _ = issue_otp(user, purpose="change_email", meta="new@example.com")

    wrong = _verify(client, headers, "new@example.com", "000000")
    assert wrong.status_code == 400
    # The code is scoped to the address it was issued for.
    mismatched = _verify(client, headers, "other@example.com", code)
    assert mismatched.status_code == 400

    db.session.expire_all()
    assert db.session.get(User, user.id).email == "old@example.com"


def test_an_address_claimed_meanwhile_is_refused(
    client, auth_headers, make_user
):
    user = make_user(email="old@example.com")
    headers = auth_headers(user)
    code, _ = issue_otp(user, purpose="change_email", meta="race@example.com")
    make_user(email="race@example.com")

    resp = _verify(client, headers, "race@example.com", code)

    assert resp.status_code == 409
    db.session.expire_all()
    assert db.session.get(User, user.id).email == "old@example.com"
