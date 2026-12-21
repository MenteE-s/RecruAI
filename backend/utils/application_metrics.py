"""Application pipeline metrics: funnel counts and stuck-state detection.

Read-only aggregates shared by the admin analytics endpoint and the scheduler
job that logs stuck states, so a dashboard and an alert cannot disagree.

"Reached a milestone" means ever reached it: a hired candidate is no longer
sitting in interview_scheduled, so current-stage counts alone would make the
funnel look like it drains backwards. Current stage plus the append-only
history are unioned for that. History predates this metric, so applications
that were rejected after an interview before history existed are undercounted
- the number is a floor, never an inflation.
"""

from datetime import datetime, timedelta

from sqlalchemy import func, or_

from ..extensions import db
from ..models import Application, ApplicationStageHistory
from .application_state import (
    APPLIED,
    HIRED,
    INTERVIEW_COMPLETED,
    INTERVIEW_SCHEDULED,
    OFFER_ACCEPTED,
    OFFER_EXTENDED,
    REJECTED,
    STAGES,
    WITHDRAWN,
)
from .timezone_utils import utc_iso

TERMINAL_STAGES = {HIRED, REJECTED, WITHDRAWN}
INTERVIEW_STAGES = {
    INTERVIEW_SCHEDULED, INTERVIEW_COMPLETED, OFFER_EXTENDED, OFFER_ACCEPTED, HIRED,
}
OFFER_STAGES = {OFFER_EXTENDED, OFFER_ACCEPTED, HIRED}


def stage_counts():
    """Current pipeline population per stage (NULL counts as applied)."""
    counts = {stage: 0 for stage in STAGES}
    rows = (
        db.session.query(Application.pipeline_stage, func.count(Application.id))
        .group_by(Application.pipeline_stage)
        .all()
    )
    for stage, number in rows:
        counts[stage or APPLIED] = counts.get(stage or APPLIED, 0) + number
    return counts


def _reached_count(stages):
    """Applications currently in ``stages`` or recorded entering them."""
    current = db.session.query(Application.id).filter(
        Application.pipeline_stage.in_(stages)
    )
    history = db.session.query(ApplicationStageHistory.application_id).filter(
        ApplicationStageHistory.to_stage.in_(stages)
    )
    combined = current.union(history).subquery()
    return int(
        db.session.query(func.count()).select_from(combined).scalar() or 0
    )


def stage_funnel():
    """Totals, per-stage population, milestone reach and conversion rates."""
    total = Application.query.count()
    milestones = {
        "applied": total,
        "interview": _reached_count(INTERVIEW_STAGES),
        "offer": _reached_count(OFFER_STAGES),
        "hired": _reached_count({HIRED}),
    }

    def rate(key):
        return round(milestones[key] / total, 3) if total else 0.0

    return {
        "total": total,
        "by_stage": stage_counts(),
        "milestones": milestones,
        "conversion": {
            "applied_to_interview": rate("interview"),
            "applied_to_offer": rate("offer"),
            "applied_to_hired": rate("hired"),
        },
    }


def stuck_applications(days=14, limit=25, now=None):
    """Applications in a non-terminal stage that have not moved in ``days``."""
    now = now or datetime.utcnow()
    cutoff = now - timedelta(days=max(1, int(days)))
    # updated_at moves on every write; applied_at is the fallback for rows
    # that predate it.
    last_move = func.coalesce(Application.updated_at, Application.applied_at)
    query = Application.query.filter(
        # A legacy NULL stage is "applied", not terminal.
        or_(
            Application.pipeline_stage.is_(None),
            Application.pipeline_stage.notin_(TERMINAL_STAGES),
        ),
        or_(last_move.is_(None), last_move < cutoff),
    ).order_by(last_move.asc())

    sample = []
    if limit:
        sample = [
            {
                "id": application.id,
                "stage": application.pipeline_stage or APPLIED,
                "updated_at": utc_iso(application.updated_at),
            }
            for application in query.limit(int(limit)).all()
        ]

    return {
        "count": query.count(),
        "days": int(days),
        "sample": sample,
    }
