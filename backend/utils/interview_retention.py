"""Retention windows for interview transcripts and recordings (I5).

Raw conversation text and call recordings are the most sensitive data the
product stores and they have no natural deletion point: the interview ends,
the rows stay forever. This module enforces a window (one year by default,
overridable with ``INTERVIEW_TRANSCRIPT_RETENTION_DAYS`` /
``INTERVIEW_RECORDING_RETENTION_DAYS``) and is called by the
``retention_cleanup`` scheduler job.

Only raw material is removed. Scores, feedback and hiring decisions survive,
so an employer keeps the record of a decision without the verbatim call, and a
learner keeps the feedback on a practice session without the dialogue.
"""

import logging
import os
from datetime import datetime, timedelta

from sqlalchemy import func, or_

from backend.extensions import db
from backend.models import Interview, Message, MockInterview

logger = logging.getLogger(__name__)

DEFAULT_TRANSCRIPT_RETENTION_DAYS = 365
DEFAULT_RECORDING_RETENTION_DAYS = 365


def _retention_days(env_name, default, override):
    """Explicit argument > environment > default; never negative."""
    if override is not None:
        return max(0, int(override))
    raw = os.getenv(env_name)
    if not raw:
        return default
    try:
        return max(0, int(raw))
    except (TypeError, ValueError):
        return default


def _storage_key(url):
    """Map a stored recording URL to its storage key; None for external URLs."""
    if not isinstance(url, str) or not url.strip():
        return None
    if url.startswith(("http://", "https://")):
        return None
    relative = url.lstrip("/")
    if relative.startswith("uploads/"):
        relative = relative[len("uploads/"):]
    return relative


def _delete_recording(url):
    """Best effort: a missing file must not block clearing the reference."""
    key = _storage_key(url)
    if not key:
        return False
    try:
        from backend.utils.storage import get_storage

        return bool(get_storage().delete(key))
    except Exception:  # noqa: BLE001 - retention must keep going for other rows
        logger.exception("could not delete recording %s", key)
        return False


def purge_expired_interview_data(now=None, transcript_days=None, recording_days=None):
    """Delete transcripts and recordings past their retention windows.

    Returns ``{"transcripts": n, "recordings": n}``. The caller owns the
    commit (the scheduler job commits once at the end).
    """
    from backend.models import ConversationMemory, ConversationMessage

    now = now or datetime.utcnow()
    transcript_days = _retention_days(
        "INTERVIEW_TRANSCRIPT_RETENTION_DAYS",
        DEFAULT_TRANSCRIPT_RETENTION_DAYS,
        transcript_days,
    )
    recording_days = _retention_days(
        "INTERVIEW_RECORDING_RETENTION_DAYS",
        DEFAULT_RECORDING_RETENTION_DAYS,
        recording_days,
    )

    # --- transcript text -------------------------------------------------
    transcript_cutoff = now - timedelta(days=transcript_days)
    transcripts = 0
    for model, column in (
        (ConversationMemory, ConversationMemory.timestamp),
        (ConversationMessage, ConversationMessage.created_at),
        (Message, Message.created_at),
    ):
        # A missing timestamp is treated as expired: holding sensitive text
        # forever because a date column is NULL is the wrong default.
        transcripts += (
            model.query
            .filter(or_(column.is_(None), column < transcript_cutoff))
            .delete(synchronize_session=False)
        )

    # Practice sessions keep their score and feedback; the dialogue goes.
    stale_practice = (
        MockInterview.query
        .filter(
            MockInterview.created_at < transcript_cutoff,
            MockInterview.transcript.isnot(None),
        )
        .all()
    )
    for row in stale_practice:
        row.transcript = None
    transcripts += len(stale_practice)

    # --- recordings ------------------------------------------------------
    # Keyed on when the interview happened, not when the row was last edited,
    # so later admin edits cannot extend a recording's life.
    recording_cutoff = now - timedelta(days=recording_days)
    recorded_at = func.coalesce(Interview.completed_at, Interview.created_at)
    expired = (
        Interview.query
        .filter(
            Interview.recording_url.isnot(None),
            or_(recorded_at.is_(None), recorded_at < recording_cutoff),
        )
        .all()
    )
    recordings = 0
    # Files first: if the transaction fails, the reference is still there and
    # the next run can finish the job.
    for interview in expired:
        _delete_recording(interview.recording_url)
        interview.recording_url = None
        recordings += 1

    return {"transcripts": transcripts, "recordings": recordings}
