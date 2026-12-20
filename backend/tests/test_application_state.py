"""The application pipeline state machine and its enforcement."""

import pytest

from backend.extensions import db
from backend.models import (
    Application,
    ApplicationStageHistory,
    OutboxEvent,
    Post,
    TeamMember,
)
from backend.utils.application_state import (
    ALLOWED_TRANSITIONS,
    HIRED,
    REJECTED,
    STAGES,
    can_transition,
    next_stages,
)


def test_every_stage_is_in_the_table():
    assert set(ALLOWED_TRANSITIONS) == set(STAGES)


@pytest.mark.parametrize("current,new", [
    ("applied", "screening"),
    ("screening", "interview_scheduled"),
    ("interview_scheduled", "interview_completed"),
    ("interview_completed", "offer_extended"),
    ("offer_extended", "offer_accepted"),
    ("offer_accepted", "hired"),
    ("applied", "withdrawn"),
    ("withdrawn", "applied"),
    ("screening", "applied"),
])
def test_allowed_moves(current, new):
    assert can_transition(current, new)


@pytest.mark.parametrize("current,new", [
    ("applied", "hired"),
    ("rejected", "screening"),
    ("hired", "screening"),
    ("applied", "not-a-stage"),
])
def test_forbidden_moves(current, new):
    assert not can_transition(current, new)


def test_noop_is_allowed():
    assert can_transition("screening", "screening")


def test_terminal_stages_have_no_forward_edges():
    assert next_stages(HIRED) == []
    assert next_stages(REJECTED) == []


def _setup(make_org, make_user, make_member):
    org = make_org()
    staff = make_user()
    make_member(org, staff, "Admin")
    candidate = make_user()
    post = Post(organization_id=org.id, title="Engineer", status="active")
    db.session.add(post)
    db.session.commit()
    application = Application(
        user_id=candidate.id, post_id=post.id, pipeline_stage="applied"
    )
    db.session.add(application)
    db.session.commit()
    return staff, application


def test_endpoint_refuses_a_forbidden_move(
    client, auth_headers, make_org, make_user, make_member
):
    staff, application = _setup(make_org, make_user, make_member)

    response = client.put(
        f"/api/applications/{application.id}",
        json={"pipeline_stage": "hired"},
        headers=auth_headers(staff),
    )

    assert response.status_code == 409
    assert response.get_json()["code"] == "invalid_stage_transition"
    assert "screening" in response.get_json()["allowed"]


def test_endpoint_allows_a_valid_move(
    client, auth_headers, make_org, make_user, make_member
):
    staff, application = _setup(make_org, make_user, make_member)

    response = client.put(
        f"/api/applications/{application.id}",
        json={"pipeline_stage": "screening"},
        headers=auth_headers(staff),
    )

    assert response.status_code == 200
    db.session.expire_all()
    assert db.session.get(Application, application.id).pipeline_stage == "screening"


def test_pipeline_route_uses_the_same_table(
    client, auth_headers, make_org, make_user, make_member
):
    staff, application = _setup(make_org, make_user, make_member)

    response = client.put(
        f"/api/pipeline/application/{application.id}/stage",
        json={"pipeline_stage": "offer_accepted"},
        headers=auth_headers(staff),
    )

    assert response.status_code == 409
    assert response.get_json()["code"] == "invalid_stage_transition"


def _updated_events():
    return [
        event
        for event in OutboxEvent.query.all()
        if (event.payload or {}).get("event_type") == "application_updated"
    ]


def test_a_real_move_enqueues_exactly_one_event(
    client, auth_headers, make_org, make_user, make_member
):
    staff, application = _setup(make_org, make_user, make_member)

    response = client.put(
        f"/api/applications/{application.id}",
        json={"pipeline_stage": "screening"},
        headers=auth_headers(staff),
    )

    assert response.status_code == 200
    events = _updated_events()
    assert len(events) == 1
    data = events[0].payload["data"]
    assert data["application_id"] == application.id
    assert data["pipeline_stage"] == "screening"


def test_a_refused_move_enqueues_no_event(
    client, auth_headers, make_org, make_user, make_member
):
    staff, application = _setup(make_org, make_user, make_member)

    response = client.put(
        f"/api/applications/{application.id}",
        json={"pipeline_stage": "hired"},
        headers=auth_headers(staff),
    )

    assert response.status_code == 409
    assert _updated_events() == []


def test_the_pipeline_route_enqueues_one_event(
    client, auth_headers, make_org, make_user, make_member
):
    staff, application = _setup(make_org, make_user, make_member)

    response = client.put(
        f"/api/pipeline/application/{application.id}/stage",
        json={"pipeline_stage": "screening"},
        headers=auth_headers(staff),
    )

    assert response.status_code == 200
    assert len(_updated_events()) == 1


def test_onboarding_cannot_jump_the_pipeline(
    client, auth_headers, make_org, make_user, make_member
):
    staff, application = _setup(make_org, make_user, make_member)
    candidate_id = application.user_id

    response = client.post(
        f"/api/applications/{application.id}/onboard",
        headers=auth_headers(staff),
    )

    assert response.status_code == 409
    assert response.get_json()["code"] == "invalid_stage_transition"
    db.session.expire_all()
    unchanged = db.session.get(Application, application.id)
    assert unchanged.pipeline_stage == "applied"
    assert not unchanged.onboarded
    assert TeamMember.query.filter_by(user_id=candidate_id).count() == 0
    assert _updated_events() == []


def test_onboarding_from_an_accepted_offer_hires_and_records_history(
    client, auth_headers, make_org, make_user, make_member
):
    staff, application = _setup(make_org, make_user, make_member)
    application.pipeline_stage = "offer_accepted"
    db.session.commit()

    response = client.post(
        f"/api/applications/{application.id}/onboard",
        headers=auth_headers(staff),
    )

    assert response.status_code == 200
    db.session.expire_all()
    hired = db.session.get(Application, application.id)
    assert hired.pipeline_stage == "hired"
    assert hired.onboarded is True
    assert TeamMember.query.filter_by(user_id=hired.user_id).count() == 1
    history = (
        ApplicationStageHistory.query
        .filter_by(application_id=application.id)
        .order_by(ApplicationStageHistory.id.desc())
        .first()
    )
    assert history.from_stage == "offer_accepted"
    assert history.to_stage == "hired"
    assert len(_updated_events()) == 1
