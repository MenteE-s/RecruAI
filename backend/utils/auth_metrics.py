"""Daily auth event counters for operators.

The security log carries the detail; counters answer "how many" without
grepping it. One key per day, so they expire by themselves. Redis when it is
available (shared across workers); process memory otherwise (dev only - a
restart clears it and each worker counts separately).

``ALERT_THRESHOLDS`` lists the daily counts worth an operator's attention.
They are advisory: the health endpoint reports breaches, nothing pages
automatically.
"""

import logging
from datetime import datetime

logger = logging.getLogger(__name__)

RETENTION_SECONDS = 8 * 86400

# name -> daily count that deserves a look
ALERT_THRESHOLDS = {
    "login_failed": 50,
    "lockout": 10,
    "refresh_reuse": 1,
    "otp_sent": 200,
}

_memory = {}


def _today():
    return datetime.utcnow().strftime("%Y-%m-%d")


def _key(name, reason=None):
    return f"auth_metric:{_today()}:{name}" + (f":{reason}" if reason else "")


def increment(name, reason=None):
    """Count one auth event. Never raises: metrics must not break auth."""
    key = _key(name, reason)
    try:
        from .cache import counter_bump

        if counter_bump(key, RETENTION_SECONDS) is not None:
            return
    except Exception:  # noqa: BLE001 - best effort by contract
        logger.debug("auth metric write failed", exc_info=True)
    _memory[key] = _memory.get(key, 0) + 1


def snapshot():
    """Today's counters as ``{name[:reason]: count}``, sorted."""
    prefix = f"auth_metric:{_today()}:"
    counts = {}

    client = None
    try:
        from .cache import _get_redis_client

        client = _get_redis_client()
    except Exception:  # noqa: BLE001 - no app context, no Redis
        client = None

    if client is not None:
        try:
            for key in client.scan_iter(match=f"{prefix}*", count=1000):
                text = key.decode() if isinstance(key, bytes) else str(key)
                counts[text[len(prefix):]] = int(client.get(key) or 0)
        except Exception:  # noqa: BLE001
            logger.debug("auth metric read failed", exc_info=True)

    for key, value in _memory.items():
        if key.startswith(prefix):
            name = key[len(prefix):]
            counts[name] = counts.get(name, 0) + value

    return dict(sorted(counts.items()))


def breaches(counts=None):
    """Thresholds reached today, aggregating reason variants, as {name: total}."""
    counts = snapshot() if counts is None else counts
    result = {}
    for name, limit in ALERT_THRESHOLDS.items():
        total = sum(
            value
            for key, value in counts.items()
            if key == name or key.startswith(name + ":")
        )
        if total >= limit:
            result[name] = total
    return result
