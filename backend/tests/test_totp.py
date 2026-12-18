"""RFC 6238 vectors and the small helpers around them."""

import base64

from backend.utils.totp import (
    generate_recovery_codes,
    generate_secret,
    hash_recovery_code,
    provisioning_uri,
    totp,
    verify_totp,
)

# RFC 6238 Appendix B, SHA-1, ASCII secret "12345678901234567890".
RFC_SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


def test_rfc6238_vectors_six_digits():
    assert totp(RFC_SECRET, at=59) == "287082"
    assert totp(RFC_SECRET, at=1111111109) == "081804"
    assert totp(RFC_SECRET, at=1234567890) == "005924"


def test_verify_accepts_current_and_adjacent_steps():
    assert verify_totp(RFC_SECRET, totp(RFC_SECRET, at=59), at=59)
    # Previous step: clock skew between server and phone.
    assert verify_totp(RFC_SECRET, totp(RFC_SECRET, at=30), at=59)
    assert not verify_totp(RFC_SECRET, "000000", at=59)


def test_verify_rejects_malformed_codes():
    for bad in ("", None, "abcdef", "12 34", "1234567"):
        assert not verify_totp(RFC_SECRET, bad, at=59)


def test_generated_secret_is_base32_and_unique():
    first, second = generate_secret(), generate_secret()

    assert first != second
    padded = first + "=" * (-len(first) % 8)
    assert len(base64.b32decode(padded)) == 20


def test_provisioning_uri_is_an_otpauth_url():
    uri = provisioning_uri("JBSWY3DPEHPK3PXP", "sania@example.com")

    assert uri.startswith("otpauth://totp/")
    assert "secret=JBSWY3DPEHPK3PXP" in uri
    assert "issuer=RecruAI" in uri


def test_recovery_codes_are_unique_and_normalized_hashes():
    codes = generate_recovery_codes(10)

    assert len(set(codes)) == 10
    assert hash_recovery_code(codes[0], "pepper") != hash_recovery_code(
        codes[1], "pepper"
    )
    assert hash_recovery_code(" AB-CD ", "pepper") == hash_recovery_code(
        "ab-cd", "pepper"
    )
