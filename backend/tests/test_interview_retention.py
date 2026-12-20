"""I5: retention windows for interview transcripts and recordings.

Raw dialogue and call recordings expire; scores, feedback and hiring records
do not. The account-deletion side (purge leaves nothing behind) is covered in
``test_account_privacy.py``.
"""

import json
from datetime import datetime, timedelta

import pytest

from backend.extensions import db
from backend.models import (
    ConversationMemory,
    ConversationMessage,
    Interview,
    Message,
    MockInterview,
)
from backend.scheduler import run_job
from backend.utils.interview_retention import purge_expired_interview_data


def _interview(user, **overrides):
    fields = dict(
        user_id=user.id,
        title="Interview",
        scheduled_at=datetime.utcnow(),
        duration_minutes=60,
        status="completed",
    )
    fields.update(overrides)
    return Interview(**fields)


def test_old_transcripts_are_deleted_and_recent_ones_kept(make_user):
    user = make_user()
    now = datetime.utcnow()
    interview = _interview(user, completed_at=now - timedelta(days=400))
    db.session.add(interview)
    db.session.flush()

    old = now - timedelta(days=400)
    db.session.add_all([
        ConversationMemory(
            interview_id=interview.id, user_id=user.id,
            message_type="user", content="old secret", timestamp=old,
        ),
        ConversationMemory(
            interview_id=interview.id, user_id=user.id,
            message_type="user", content="recent", timestamp=now,
        ),
        ConversationMessage(
            interview_id=interview.id, sender_type="user",
            sender_user_id=user.id, content="old secret", created_at=old,
        ),
        ConversationMessage(
            interview_id=interview.id, sender_type="user",
            sender_user_id=user.id, content="recent", created_at=now,
        ),
        Message(
            interview_id=interview.id, user_id=user.id,
            content="old secret", created_at=old,
        ),
        Message(
            interview_id=interview.id, user_id=user.id,
            content="recent", created_at=now,
        ),
    ])
    stale_practice = MockInterview(
        user_id=user.id,
        status="completed",
        transcript=json.dumps([{"role": "user", "content": "old secret"}]),
        feedback=json.dumps({"summary": "keep this"}),
        overall_score=80,
        created_at=old,
    )
    fresh_practice = MockInterview(
        user_id=user.id,
        status="completed",
        transcript=json.dumps([{"role": "user", "content": "recent"}]),
        created_at=now,
    )
    db.session.add_all([stale_practice, fresh_practice])
    db.session.commit()

    result = purge_expired_interview_data(now=now)
    db.session.commit()

    # 3 deleted rows + 1 cleared practice transcript.
    assert result == {"transcripts": 4, "recordings": 0}
    assert ConversationMemory.query.count() == 1
    assert ConversationMemory.query.one().content == "recent"
    assert ConversationMessage.query.count() == 1
    assert ConversationMessage.query.one().content == "recent"
    assert Message.query.count() == 1
    assert Message.query.one().content == "recent"

    db.session.expire_all()
    stale = db.session.get(MockInterview, stale_practice.id)
    assert stale.transcript is None
    # The assessment survives the dialogue.
    assert stale.get_feedback() == {"summary": "keep this"}
    assert stale.overall_score == 80
    fresh = db.session.get(MockInterview, fresh_practice.id)
    assert fresh.get_transcript()


def test_expired_recordings_are_deleted_from_storage_and_cleared(
    tmp_path, monkeypatch, make_user
):
    from backend.utils.storage import LocalStorage

    monkeypatch.setattr(
        "backend.utils.storage.get_storage", lambda: LocalStorage(tmp_path)
    )
    (tmp_path / "recordings").mkdir()
    old_file = tmp_path / "recordings" / "old.mp4"
    old_file.write_bytes(b"video")
    fresh_file = tmp_path / "recordings" / "new.mp4"
    fresh_file.write_bytes(b"video")

    user = make_user()
    now = datetime.utcnow()
    old = _interview(
        user,
        created_at=now - timedelta(days=400),
        completed_at=now - timedelta(days=400),
        recording_url="/uploads/recordings/old.mp4",
    )
    fresh = _interview(
        user,
        created_at=now,
        completed_at=now,
        recording_url="/uploads/recordings/new.mp4",
    )
    # An external URL has no stored file, but the reference still expires.
    external = _interview(
        user,
        created_at=now - timedelta(days=400),
        recording_url="https://cdn.example.com/elsewhere.mp4",
    )
    db.session.add_all([old, fresh, external])
    db.session.commit()

    result = purge_expired_interview_data(now=now)
    db.session.commit()

    assert result["recordings"] == 2
    assert not old_file.exists()
    assert fresh_file.exists()
    db.session.expire_all()
    assert db.session.get(Interview, old.id).recording_url is None
    assert db.session.get(Interview, external.id).recording_url is None
    assert (
        db.session.get(Interview, fresh.id).recording_url
        == "/uploads/recordings/new.mp4"
    )


def test_retention_window_is_configurable(monkeypatch, make_user):
    monkeypatch.setenv("INTERVIEW_TRANSCRIPT_RETENTION_DAYS", "7")
    user = make_user()
    now = datetime.utcnow()
    interview = _interview(user)
    db.session.add(interview)
    db.session.flush()
    db.session.add_all([
        Message(
            interview_id=interview.id, user_id=user.id,
            content="8 days", created_at=now - timedelta(days=8),
        ),
        Message(
            interview_id=interview.id, user_id=user.id,
            content="6 days", created_at=now - timedelta(days=6),
        ),
    ])
    db.session.commit()

    assert purge_expired_interview_data(now=now)["transcripts"] == 1
    assert [row.content for row in Message.query.all()] == ["6 days"]


@pytest.mark.committed_db
def test_retention_cleanup_job_includes_interview_data(app, make_user):
    user = make_user()
    interview = _interview(user)
    db.session.add(interview)
    db.session.flush()
    db.session.add(
        Message(
            interview_id=interview.id, user_id=user.id,
            content="old secret",
            created_at=datetime.utcnow() - timedelta(days=400),
        )
    )
    db.session.commit()

    result = run_job(app, "retention_cleanup")

    assert result["status"] == "success"
    assert result["rows_updated"] >= 1
    assert Message.query.count() == 0
