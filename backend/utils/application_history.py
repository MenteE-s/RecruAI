"""Record application status/stage transitions in the append-only history.

Usage in a route:

    before = snapshot(application)
    application.pipeline_stage = "screening"
    record_transition(application, before, source="org", changed_by_user_id=user.id)
    db.session.commit()
"""

from backend.extensions import db
from backend.models import ApplicationStageHistory

VALID_SOURCES = {"org", "candidate", "system"}


def snapshot(application):
    """Capture the fields the history compares."""
    return application.status, application.pipeline_stage


def record_transition(application, before, source="org", changed_by_user_id=None):
    """Add a history row if status/stage changed. Returns the row or None."""
    old_status, old_stage = before
    if old_status == application.status and old_stage == application.pipeline_stage:
        return None
    if source not in VALID_SOURCES:
        source = "system"
    row = ApplicationStageHistory(
        application_id=application.id,
        from_status=old_status,
        to_status=application.status,
        from_stage=old_stage,
        to_stage=application.pipeline_stage,
        changed_by_user_id=changed_by_user_id,
        source=source,
    )
    db.session.add(row)
    return row
