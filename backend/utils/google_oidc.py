"""Verify Google ID tokens from Google Identity Services.

The SPA gets an ID token from Google and posts it to the API. We verify it
here against Google's published JWKS (cached in-process), checking the
signature, issuer, audience and expiry, and require a verified email.

This is OIDC ID-token verification, not the authorization-code exchange, so
no client secret is involved or shipped to the browser.

Never trust the token's claims before ``verify_google_id_token`` returns.
"""

import json
import logging
import threading
import time

import jwt
import requests
from jwt.algorithms import RSAAlgorithm

logger = logging.getLogger(__name__)

GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("accounts.google.com", "https://accounts.google.com")
_JWKS_TTL_SECONDS = 3600

_lock = threading.Lock()
_jwks_cache = {"keys": None, "fetched_at": 0.0}


def _fetch_jwks(force=False):
    now = time.time()
    with _lock:
        fresh = (
            _jwks_cache["keys"] is not None
            and not force
            and now - _jwks_cache["fetched_at"] < _JWKS_TTL_SECONDS
        )
        if fresh:
            return _jwks_cache["keys"]

    resp = requests.get(GOOGLE_JWKS_URL, timeout=5)
    resp.raise_for_status()
    keys = resp.json().get("keys", [])
    with _lock:
        _jwks_cache["keys"] = keys
        _jwks_cache["fetched_at"] = time.time()
    return keys


def _signing_key(kid):
    for key in _fetch_jwks():
        if key.get("kid") == kid:
            return RSAAlgorithm.from_jwk(json.dumps(key))
    # Unknown kid: Google rotates keys, so refetch once before failing.
    for key in _fetch_jwks(force=True):
        if key.get("kid") == kid:
            return RSAAlgorithm.from_jwk(json.dumps(key))
    raise ValueError("unknown Google signing key")


def verify_google_id_token(token, client_id):
    """Return the verified claims for ``token`` or raise ``ValueError``."""
    if not token or not isinstance(token, str) or len(token) > 8192:
        raise ValueError("invalid token")
    if not client_id:
        raise ValueError("Google client id is not configured")

    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "RS256":
            raise ValueError("unexpected algorithm")
        key = _signing_key(header.get("kid"))
        claims = jwt.decode(
            token,
            key=key,
            algorithms=["RS256"],
            audience=client_id,
            issuer=list(GOOGLE_ISSUERS),
            options={"require": ["exp", "iat", "sub", "aud", "iss"]},
        )
    except jwt.PyJWTError as exc:
        raise ValueError("invalid Google token") from exc

    # Google sends a boolean; accept "true"/"1" strings for robustness, but
    # anything else (false, missing) is rejected: an unverified provider email
    # must never be trusted for linking.
    if str(claims.get("email_verified")).lower() not in ("true", "1"):
        raise ValueError("Google email is not verified")
    if not claims.get("email"):
        raise ValueError("Google token has no email")
    return claims


def reset_jwks_cache():
    """Test helper: forget cached Google signing keys."""
    with _lock:
        _jwks_cache["keys"] = None
        _jwks_cache["fetched_at"] = 0.0
