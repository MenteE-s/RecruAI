"""Check a password against Have I Been Pwned's k-anonymity range API.

Only the first five SHA-1 hex characters ever leave the server; the rest is
matched locally against the returned suffix list.
"""

import hashlib
import logging

import requests

logger = logging.getLogger(__name__)

HIBP_RANGE_URL = "https://api.pwnedpasswords.com/range/"
TIMEOUT_SECONDS = 3


def breach_count(password):
    """Number of breaches containing this password (0 when unknown)."""
    if not password:
        return 0
    digest = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    prefix, suffix = digest[:5], digest[5:]
    try:
        resp = requests.get(f"{HIBP_RANGE_URL}{prefix}", timeout=TIMEOUT_SECONDS)
        resp.raise_for_status()
    except requests.RequestException:
        # Fail open: a network outage must not block signups or resets.
        logger.warning("Password breach check unavailable")
        return 0
    for line in (resp.text or "").splitlines():
        candidate, _, count = line.partition(":")
        if candidate.strip().upper() == suffix:
            try:
                return int(count)
            except ValueError:
                return 0
    return 0


def is_password_breached(password):
    return breach_count(password) > 0
