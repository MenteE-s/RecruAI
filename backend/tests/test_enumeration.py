"""A4: auth responses must not reveal whether an email is registered."""


def _otp_request(client, email):
    return client.post("/api/auth/otp/request", json={"email": email})


def test_otp_request_is_uniform_for_known_verified_and_unknown(client, make_user):
    unverified = make_user(email="unverified@example.com", verified=False)
    verified = make_user(email="verified@example.com", verified=True)

    responses = [
        _otp_request(client, unverified.email),
        _otp_request(client, verified.email),
        _otp_request(client, "nobody@example.com"),
    ]

    assert [r.status_code for r in responses] == [200, 200, 200]
    bodies = [r.get_json() for r in responses]
    assert bodies[0] == bodies[1] == bodies[2]


def test_otp_request_hides_the_resend_cooldown(client, make_user):
    user = make_user(email="cooldown@example.com", verified=False)

    first = _otp_request(client, user.email)
    second = _otp_request(client, user.email)

    assert first.status_code == second.status_code == 200
    assert first.get_json() == second.get_json()


def test_forgot_password_is_uniform_for_known_and_unknown(client, make_user):
    make_user(email="exists@example.com")

    known = client.post(
        "/api/auth/password/forgot", json={"email": "exists@example.com"}
    )
    unknown = client.post(
        "/api/auth/password/forgot", json={"email": "nobody@example.com"}
    )

    assert known.status_code == unknown.status_code == 200
    assert known.get_json() == unknown.get_json()
