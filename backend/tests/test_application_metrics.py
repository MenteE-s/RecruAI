"""Application funnel metrics, stuck-state detection and the admin endpoint."""

from datetime import datetime, timedelta

from backend.extensions import db
from backend.models import Application, ApplicationStageHistory, Post
from backend.scheduler import JOB_DEFINITIONS, run_job
from backend.utils.application_metrics import stage_funnel, stuck_applications


def _post(org):
    post = Post(organization_id=org.id, title="Engineer", status="active")
    db.session.add(post)
    db.session.commit()
    return post


def _application(make_user, post, stage="applied", updated_at=None):
    application = Application(
        user_id=make_user().id, post_id=post.id, pipeline_stage=stage
    )
    if updated_at is not None:
        application.updated_at = updated_at
    db.session.add(application)
    db.session.commit()
    return application


def test_funnel_counts_current_and_ever_reached(make_org, make_user):
    post = _post(make_org())
    _application(make_user, post, "screening")
    rejected = _application(make_user, post, "rejected")
    _application(make_user, post, "hired")
    db.session.add(ApplicationStageHistory(
        application_id=rejected.id,
        from_stage="applied",
        to_stage="interview_scheduled",
        source="org",
    ))
    db.session.commit()

    funnel = stage_funnel()

    assert funnel["total"] == 3
    assert funnel["by_stage"]["screening"] == 1
    assert funnel["by_stage"]["rejected"] == 1
    assert funnel["by_stage"]["hired"] == 1
    # hired counts for every milestone; the rejected row only via its history.
    assert funnel["milestones"]["interview"] == 2
    assert funnel["milestones"]["offer"] == 1
    assert funnel["milestones"]["hired"] == 1
    assert funnel["conversion"]["applied_to_interview"] == round(2 / 3, 3)
    assert funnel["conversion"]["applied_to_hired"] == round(1 / 3, 3)


def test_funnel_is_empty_safe(app):
    funnel = stage_funnel()

    assert funnel["total"] == 0
    assert funnel["conversion"]["applied_to_offer"] == 0.0


def test_stuck_applications_ignore_terminal_and_recent_rows(make_org, make_user):
    post = _post(make_org())
    now = datetime.utcnow()
    stale = _application(make_user, post, "screening", now - timedelta(days=30))
    _application(make_user, post, "rejected", now - timedelta(days=30))
    _application(make_user, post, "applied", now)

    stuck = stuck_applications(days=14, now=now)

    assert stuck["count"] == 1
    assert [row["id"] for row in stuck["sample"]] == [stale.id]
    assert stuck["sample"][0]["stage"] == "screening"


def test_stuck_uses_applied_at_when_updated_at_is_missing(make_org, make_user):
    post = _post(make_org())
    now = datetime.utcnow()
    old = _application(make_user, post, "applied")
    old.updated_at = None
    old.applied_at = now - timedelta(days=40)
    db.session.commit()

    assert stuck_applications(days=14, now=now)["count"] == 1


def test_admin_endpoint_is_superadmin_only(client, auth_headers, make_user):
    assert client.get("/api/admin/analytics/applications").status_code == 401

    normal = make_user()
    assert client.get(
        "/api/admin/analytics/applications", headers=auth_headers(normal)
    ).status_code == 403

    admin = make_user(is_superadmin=True)
    response = client.get(
        "/api/admin/analytics/applications?stuck_days=7",
        headers=auth_headers(admin),
    )
    assert response.status_code == 200
    body = response.get_json()
    assert {"total", "by_stage", "milestones", "conversion", "stuck"} <= set(body)
    assert body["stuck"]["days"] == 7


def test_the_metrics_job_is_registered_and_runs(app):
    from backend.models import SchedulerRun

    assert "application_metrics" in JOB_DEFINITIONS

    result = run_job(app, "application_metrics")

    assert result["status"] == "success"
    run = (
        SchedulerRun.query
        .filter_by(job_name="application_metrics")
        .order_by(SchedulerRun.id.desc())
        .first()
    )
    assert "total=" in (run.detail or "")
