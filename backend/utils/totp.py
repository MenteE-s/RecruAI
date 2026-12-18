"""Minimal RFC 6238 TOTP (SHA-1, 6 digits, 30 s) and recovery codes.

Deliberately dependency-free: the whole algorithm is a few lines of HMAC, and
adding an auth-critical third-party package for it is more surface, not less.
"""

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

DIGITS = 6
PERIOD = 30


def generate_secret() -> str:
    """A fresh 160-bit secret, base32 (what authenticator apps expect)."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _key(secret: str) -> bytes:
    padded = secret + "=" * (-len(secret) % 8)
    return base64.b32decode(padded, casefold=True)


def totp(secret: str, at: float = None, period: int = PERIOD, digits: int = DIGITS) -> str:
    counter = int((time.time() if at is None else at) // period)
    digest = hmac.new(
        _key(secret), struct.pack(">Q", counter), hashlib.sha1
    ).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return str(value % (10 ** digits)).zfill(digits)


def verify_totp(
    secret: str, code: str, at: float = None, window: int = 1, period: int = PERIOD
) -> bool:
    """Constant-time check accepting the neighbouring steps for clock skew."""
    if not secret or not code:
        return False
    candidate = str(code).strip().replace(" ", "")
    if not candidate.isdigit() or len(candidate) != DIGITS:
        return False
    now = time.time() if at is None else at
    matched = False
    for offset in range(-window, window + 1):
        expected = totp(secret, at=now + offset * period)
        matched = hmac.compare_digest(expected, candidate) or matched
    return matched


def provisioning_uri(secret: str, account_name: str, issuer: str = "RecruAI") -> str:
    label = quote(f"{issuer}:{account_name}")
    return (
        f"otpauth://totp/{label}?secret={secret}"
        f"&issuer={quote(issuer)}&algorithm=SHA1&digits={DIGITS}&period={PERIOD}"
    )


def generate_recovery_codes(count: int = 10) -> list:
    return [
        f"{secrets.token_hex(2)}-{secrets.token_hex(2)}-{secrets.token_hex(2)}"
        for _ in range(count)
    ]


def hash_recovery_code(code: str, pepper: str) -> str:
    normalized = (code or "").strip().lower().replace(" ", "")
    return hmac.new(
        pepper.encode("utf-8"), normalized.encode("utf-8"), hashlib.sha256
    ).hexdigest()
