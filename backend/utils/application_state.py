"""The application pipeline as an explicit state machine.

Stage moves used to be validated only as "is this a known stage", which
allows nonsense like rejected -> hired or skipping the interview entirely.
This table is the single answer to "may this move happen".

Candidate paths are included: withdraw from anywhere, and re-applying reopens
a withdrawn row (see create_application).
"""

APPLIED = "applied"
SCREENING = "screening"
INTERVIEW_SCHEDULED = "interview_scheduled"
INTERVIEW_COMPLETED = "interview_completed"
OFFER_EXTENDED = "offer_extended"
OFFER_ACCEPTED = "offer_accepted"
HIRED = "hired"
REJECTED = "rejected"
WITHDRAWN = "withdrawn"

STAGES = (
    APPLIED,
    SCREENING,
    INTERVIEW_SCHEDULED,
    INTERVIEW_COMPLETED,
    OFFER_EXTENDED,
    OFFER_ACCEPTED,
    HIRED,
    REJECTED,
    WITHDRAWN,
)

# Forward progress, back-steps that make sense (reschedule, re-screen), and
# the two exits. HIRED and REJECTED are terminal.
ALLOWED_TRANSITIONS = {
    # A recruiter may schedule straight from applied; screening is optional.
    APPLIED: {SCREENING, INTERVIEW_SCHEDULED, REJECTED, WITHDRAWN},
    SCREENING: {INTERVIEW_SCHEDULED, APPLIED, REJECTED, WITHDRAWN},
    INTERVIEW_SCHEDULED: {INTERVIEW_COMPLETED, SCREENING, REJECTED, WITHDRAWN},
    INTERVIEW_COMPLETED: {OFFER_EXTENDED, INTERVIEW_SCHEDULED, REJECTED, WITHDRAWN},
    OFFER_EXTENDED: {OFFER_ACCEPTED, REJECTED, WITHDRAWN},
    OFFER_ACCEPTED: {HIRED, OFFER_EXTENDED, WITHDRAWN},
    HIRED: set(),
    REJECTED: set(),
    # Re-applying reopens the same row.
    WITHDRAWN: {APPLIED},
}


def can_transition(current: str, new: str) -> bool:
    """May an application move from ``current`` to ``new``?

    Unknown targets are refused, a no-op is allowed, and a missing current
    stage (legacy rows) is treated as ``applied``.
    """
    if new not in STAGES:
        return False
    if current == new:
        return True
    return new in ALLOWED_TRANSITIONS.get(current or APPLIED, set())


def next_stages(current: str) -> list:
    """Stages the application may move to, for error messages and the UI."""
    return sorted(ALLOWED_TRANSITIONS.get(current or APPLIED, set()))
