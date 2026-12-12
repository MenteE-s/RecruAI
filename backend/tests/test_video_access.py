"""Access matrix for the video (LiveKit) endpoints.

LiveKit is not configured in tests, so an authorized request stops at the
503 "not configured" check - which still proves authorization passed.
"""

from datetime import datetime, timedelta

from backend.extensions import db
from backend.models import Interview


def _interview(make_org, make_user, make_member, role="Viewer"):
    org = make_org()
    staff = make_user()
    make_member(org, staff, role)
    candidate = make_user()
    interview = Interview(
        title="Video round",
        scheduled_at=datetime.utcnow() + timedelta(days=1),
        user_id=candidate.id,
        organization_id=org.id,
        status="scheduled",
        interview_type="ai_video",
    )
    db.session.add(interview)
    db.session.commit()
    return interview, candidate, staff


def test_video_token_requires_auth(client):
    assert client.post("/api/interviews/1/video-token").status_code == 401


def test_video_token_denied_to_foreign_user(
    client, auth_headers, make_org, make_user, make_member
):
    interview, _, _ = _interview(make_org, make_user, make_member)
    outsider = make_user()
    resp = client.post(
        f"/api/interviews/{interview.id}/video-token", headers=auth_headers(outsider)
    )
    assert resp.status_code == 403


def test_video_token_allowed_for_candidate_and_viewer(
    client, auth_headers, make_org, make_user, make_member
):
    interview, candidate, viewer = _interview(make_org, make_user, make_member, "Viewer")
    for user in (candidate, viewer):
        resp = client.post(
            f"/api/interviews/{interview.id}/video-token", headers=auth_headers(user)
        )
        # Authorized, but video is not configured in tests.
        assert resp.status_code == 503, (user.id, resp.status_code)


def test_recording_start_requires_manage(
    client, auth_headers, make_org, make_user, make_member
):
    interview, candidate, viewer = _interview(make_org, make_user, make_member, "Viewer")
    for user in (candidate, viewer):
        resp = client.post(
            f"/api/interviews/{interview.id}/recording/start", headers=auth_headers(user)
        )
        assert resp.status_code == 403, (user.id, resp.status_code)


def test_recording_start_allowed_for_admin(
    client, auth_headers, make_org, make_user, make_member
):
    interview, _, admin = _interview(make_org, make_user, make_member, "Admin")
    resp = client.post(
        f"/api/interviews/{interview.id}/recording/start", headers=auth_headers(admin)
    )
    assert resp.status_code == 503


def test_recording_status_visibility(
    client, auth_headers, make_org, make_user, make_member
):
    interview, candidate, viewer = _interview(make_org, make_user, make_member, "Viewer")
    outsider = make_user()

    assert client.get(f"/api/interviews/{interview.id}/recording/status").status_code == 401
    assert (
        client.get(
            f"/api/interviews/{interview.id}/recording/status",
            headers=auth_headers(outsider),
        ).status_code
        == 403
    )
    for user in (candidate, viewer):
        resp = client.get(
            f"/api/interviews/{interview.id}/recording/status", headers=auth_headers(user)
        )
        assert resp.status_code == 200
        assert resp.get_json()["configured"] is False
