"""Interview AI chat: authz, one model call per reply, refusals not persisted."""

from datetime import datetime

from backend.extensions import db
from backend.models import ConversationMessage, Interview, PracticeAIAgent


def _interview(make_user):
    user = make_user()
    agent = PracticeAIAgent(
        user_id=user.id,
        name="Coach",
        industry="General",
        system_prompt="Be helpful.",
        is_active=True,
    )
    db.session.add(agent)
    db.session.flush()
    interview = Interview(
        user_id=user.id,
        title="Backend interview",
        scheduled_at=datetime.utcnow(),
        duration_minutes=30,
        status="in_progress",
        practice_ai_agent_id=agent.id,
    )
    db.session.add(interview)
    db.session.commit()
    return user, agent, interview


def test_chat_requires_auth(client):
    assert client.post(
        "/api/interviews/1/chat", json={"message": "hi"}
    ).status_code == 401


def test_chat_validates_input_and_access(client, auth_headers, make_user):
    user, _agent, interview = _interview(make_user)
    headers = auth_headers(user)

    assert client.post(
        f"/api/interviews/{interview.id}/chat", json={}, headers=headers
    ).status_code == 400
    assert client.post(
        "/api/interviews/99999/chat", json={"message": "hi"}, headers=headers
    ).status_code == 404

    stranger = make_user()
    assert client.post(
        f"/api/interviews/{interview.id}/chat",
        json={"message": "hi"},
        headers=auth_headers(stranger),
    ).status_code == 403


def test_one_model_call_per_message_even_with_thinking(
    client, auth_headers, make_user, monkeypatch
):
    from backend.api.interviews import ai_chat as module

    user, _agent, interview = _interview(make_user)
    calls = []
    monkeypatch.setattr(
        module,
        "generate_agent_response",
        lambda *args, **kwargs: calls.append(args) or "Tell me about a project.",
    )

    class FakeThinking:
        def analyze_context(self, *args, **kwargs):
            return {"topics": []}

        def generate_reasoning(self, *args, **kwargs):
            return {"response_strategy": "ask"}

        def validate_reasoning(self, *args, **kwargs):
            return {"is_acceptable": True}

    monkeypatch.setattr(module, "ThinkingModule", FakeThinking)

    resp = client.post(
        f"/api/interviews/{interview.id}/chat",
        json={"message": "Hi", "enable_thinking": True},
        headers=auth_headers(user),
    )

    assert resp.status_code == 200
    # The reply used to be generated twice (the first one discarded).
    assert len(calls) == 1
    messages = ConversationMessage.query.filter_by(interview_id=interview.id).all()
    assert sorted(m.sender_type for m in messages) == ["agent", "user"]


def test_a_thinking_failure_does_not_block_the_reply(
    client, auth_headers, make_user, monkeypatch
):
    from backend.api.interviews import ai_chat as module

    user, _agent, interview = _interview(make_user)

    class BrokenThinking:
        def analyze_context(self, *args, **kwargs):
            raise RuntimeError("thinking provider down")

    monkeypatch.setattr(module, "ThinkingModule", BrokenThinking)
    monkeypatch.setattr(module, "generate_agent_response", lambda *a, **k: "Reply")

    resp = client.post(
        f"/api/interviews/{interview.id}/chat",
        json={"message": "Hi", "enable_thinking": True},
        headers=auth_headers(user),
    )

    assert resp.status_code == 200
    assert resp.get_json()["response"] == "Reply"


def test_a_provider_refusal_is_reported_and_not_persisted(
    client, auth_headers, make_user, monkeypatch
):
    from backend.api.interviews import ai_chat as module

    user, _agent, interview = _interview(make_user)

    class RefusingAIService:
        def generate_response(self, *args, **kwargs):
            return (
                "I apologize, but I'm having trouble processing your response "
                "right now. Could you please try again?"
            )

    monkeypatch.setattr(module, "get_ai_service", lambda: RefusingAIService())

    resp = client.post(
        f"/api/interviews/{interview.id}/chat",
        json={"message": "Hi", "enable_thinking": False},
        headers=auth_headers(user),
    )

    assert resp.status_code == 503
    # The candidate's message is kept; the refusal is not stored as an agent turn.
    assert ConversationMessage.query.filter_by(
        interview_id=interview.id, sender_type="user"
    ).count() == 1
    assert ConversationMessage.query.filter_by(
        interview_id=interview.id, sender_type="agent"
    ).count() == 0
