"""Application transition authorization + audit trail.

Org roles come from the permission matrix in utils/org_permissions.py:
Admin/HR/Manager may manage hiring; Interviewer/Viewer may only view;
Employee has no org permissions. Candidates may only act on their own
applications.
"""

from backend.extensions import db
from backend.models import Application, ApplicationStageHistory, Post


def _setup(make_org, make_user, make_member, role="Admin"):
    org = make_org()
    staff = make_user()
    make_member(org, staff, role)
    candidate = make_user()
    post = Post(organization_id=org.id, title="Engineer", status="active")
    db.session.add(post)
    db.session.commit()
    application = Application(
        user_id=candidate.id,
        post_id=post.id,
        status="pending",
        pipeline_stage="applied",
    )
    db.session.add(application)
    db.session.commit()
    return staff, candidate, application


def _update_stage(client, auth_headers, user, application, stage="screening"):
    return client.put(
        f"/api/applications/{application.id}",
        json={"pipeline_stage": stage},
        headers=auth_headers(user),
    )


def test_admin_update_records_history(
    client, auth_headers, make_org, make_user, make_member
):
    staff, _, application = _setup(make_org, make_user, make_member, "Admin")

    resp = _update_stage(client, auth_headers, staff, application)
    assert resp.status_code == 200

    rows = ApplicationStageHistory.query.filter_by(application_id=application.id).all()
    assert len(rows) == 1
    row = rows[0]
    assert row.from_stage == "applied" and row.to_stage == "screening"
    assert row.changed_by_user_id == staff.id
    assert row.source == "org"


def test_pipeline_stage_endpoint_records_history(
    client, auth_headers, make_org, make_user, make_member
):
    staff, _, application = _setup(make_org, make_user, make_member, "Manager")

    resp = client.put(
        f"/api/pipeline/application/{application.id}/stage",
        json={"pipeline_stage": "interview_scheduled"},
        headers=auth_headers(staff),
    )
    assert resp.status_code == 200
    assert ApplicationStageHistory.query.count() == 1


def test_viewer_cannot_update(
    client, auth_headers, make_org, make_user, make_member
):
    staff, _, application = _setup(make_org, make_user, make_member, "Viewer")

    assert _update_stage(client, auth_headers, staff, application).status_code == 403
    assert ApplicationStageHistory.query.count() == 0


def test_interviewer_cannot_update(
    client, auth_headers, make_org, make_user, make_member
):
    staff, _, application = _setup(make_org, make_user, make_member, "Interviewer")

    assert _update_stage(client, auth_headers, staff, application).status_code == 403
    assert ApplicationStageHistory.query.count() == 0


def test_employee_cannot_update(
    client, auth_headers, make_org, make_user, make_member
):
    staff, _, application = _setup(make_org, make_user, make_member, "Employee")

    assert _update_stage(client, auth_headers, staff, application).status_code == 403


def test_hr_can_update(client, auth_headers, make_org, make_user, make_member):
    staff, _, application = _setup(make_org, make_user, make_member, "HR")

    assert _update_stage(client, auth_headers, staff, application).status_code == 200


def test_member_of_other_org_cannot_update(
    client, auth_headers, make_org, make_user, make_member
):
    _, _, application = _setup(make_org, make_user, make_member, "Admin")
    outsider = make_user()
    make_member(make_org(), outsider, "Admin")

    assert _update_stage(client, auth_headers, outsider, application).status_code == 403


def test_candidate_withdraw_records_history(
    client, auth_headers, make_org, make_user, make_member
):
    _, candidate, application = _setup(make_org, make_user, make_member, "Admin")

    resp = client.delete(
        f"/api/applied-jobs/{application.id}", headers=auth_headers(candidate)
    )
    assert resp.status_code == 200

    row = ApplicationStageHistory.query.filter_by(application_id=application.id).one()
    assert row.source == "candidate"
    assert row.to_status == "withdrawn"
    assert row.to_stage == "withdrawn"


def test_other_candidate_cannot_withdraw(
    client, auth_headers, make_org, make_user, make_member
):
    _, _, application = _setup(make_org, make_user, make_member, "Admin")
    intruder = make_user()

    resp = client.delete(
        f"/api/applied-jobs/{application.id}", headers=auth_headers(intruder)
    )
    assert resp.status_code == 403
    assert ApplicationStageHistory.query.count() == 0


def test_history_endpoint_access(
    client, auth_headers, make_org, make_user, make_member
):
    staff, candidate, application = _setup(make_org, make_user, make_member, "Admin")
    viewer = make_user()
    make_member(application.post.organization, viewer, "Viewer")
    outsider = make_user()

    url = f"/api/applications/{application.id}/history"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=auth_headers(candidate)).status_code == 200
    assert client.get(url, headers=auth_headers(staff)).status_code == 200
    assert client.get(url, headers=auth_headers(viewer)).status_code == 200
    assert client.get(url, headers=auth_headers(outsider)).status_code == 403
