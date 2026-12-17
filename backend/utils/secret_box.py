"""At-rest encryption for small secrets (TOTP seeds).

Keyed from the app's SECRET_KEY, so rotating SECRET_KEY invalidates stored MFA
seeds (users re-enroll) rather than silently decrypting to garbage.
"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app


def _fernet() -> Fernet:
    material = (
        str(current_app.config.get("SECRET_KEY", "")) + ":recruai-mfa-secret"
    ).encode("utf-8")
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(material).digest()))


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt((value or "").encode("utf-8")).decode("ascii")


def decrypt_secret(value: str):
    if not value:
        return None
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        return None
