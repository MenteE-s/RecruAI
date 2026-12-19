"""J5: embedding refresh lifecycle for profiles and jobs.

Edits enqueue one coalesced row in the same transaction; the scheduler job
re-embeds from the current rows, backs off on provider failures, and drops
requests for entities that no longer exist.
"""

from datetime import datetime, timedelta
import json

import pytest

from backend.config import Config
from backend.extensions import db
from backend.models import (
    EmbeddingRefresh,
    JobEmbedding,
    Post,
    ProfileEmbedding,
)
from backend.recommendations.tools.embedder import RecommendationEmbedder
from backend.scheduler import JOB_DEFINITIONS, run_job
from backend.utils.embedding_refresh import MAX_ATTEMPTS, process_refresh_queue


@pytest.fixture
def fake_embeddings(monkeypatch):
    """Record every text sent to the provider and return a fixed vector."""
    calls = []
    dimensions = Config().EMBEDDING_DIMENSIONS

    def _embed(self, text):
        calls.append(text)
        return [0.01] * dimensions

    monkeypatch.setattr(RecommendationEmbedder, "embed_text", _embed)
    return calls


def _queue(entity_type, entity_id):
    return EmbeddingRefresh.query.filter_by(
        entity_type=entity_type, entity_id=str(entity_id)
    ).all()


def _make_post(org, **overrides):
    fields = dict(
        organization_id=org.id,
        title="Backend Engineer",
        description="Build Python APIs",
        requirements=json.dumps(["Python", "PostgreSQL"]),
        location="Remote",
        employment_type="Full-time",
        category="Software Engineering",
        status="active",
    )
    fields.update(overrides)
    post = Post(**fields)
    db.session.add(post)
    db.session.commit()
    return post


def test_profile_edits_coalesce_and_refresh_in_one_cycle(
    client, auth_headers, make_user, fake_embeddings
):
    user = make_user()
    headers = auth_headers(user)

    created = client.post(
        "/api/profile/sections",
        json={"section_type": "summary", "section_data": {"summary": "ML engineer"}},
        headers=headers,
    )
    assert created.status_code == 201
    # The sections endpoint upserts by section_type on POST.
    updated = client.post(
        "/api/profile/sections",
        json={
            "section_type": "summary",
            "section_data": {"summary": "Senior ML engineer"},
        },
        headers=headers,
    )
    assert updated.status_code == 200

    # Both saves coalesced into one pending refresh; nothing was embedded inline.
    pending = _queue("profile", user.id)
    assert len(pending) == 1
    assert pending[0].attempts == 0
    assert fake_embeddings == []
    assert ProfileEmbedding.query.filter_by(user_id=str(user.id)).count() == 0

    result = process_refresh_queue()

    assert result["processed"] == 1
    assert result["failed"] == 0
    assert _queue("profile", user.id) == []
    stored = ProfileEmbedding.query.filter_by(user_id=str(user.id)).one()
    assert "Senior ML engineer" in stored.profile_content
    assert len(fake_embeddings) == 1


def test_a_skill_change_feeds_the_same_pipeline(
    client, auth_headers, make_user, fake_embeddings
):
    user = make_user()
    headers = auth_headers(user)

    created = client.post(
        "/api/profile/skills", json={"name": "Python"}, headers=headers
    )
    assert created.status_code == 201

    assert len(_queue("profile", user.id)) == 1
    assert process_refresh_queue()["processed"] == 1
    stored = ProfileEmbedding.query.filter_by(user_id=str(user.id)).one()
    assert stored.skills_count == 1
    assert "Skills: Python" in stored.profile_content

    # A delete queues another refresh and the stored text drops the skill.
    skill_id = created.get_json()["skill"]["id"]
    deleted = client.delete(f"/api/profile/skills/{skill_id}", headers=headers)
    assert deleted.status_code == 200
    assert len(_queue("profile", user.id)) == 1

    assert process_refresh_queue()["processed"] == 1
    refreshed = ProfileEmbedding.query.filter_by(user_id=str(user.id)).one()
    assert refreshed.skills_count == 0
    assert "Skills:" not in refreshed.profile_content


def test_job_create_update_enqueue_and_refresh(
    client, auth_headers, make_org, make_user, make_member, fake_embeddings
):
    org = make_org()
    staff = make_user()
    make_member(org, staff, "Admin")
    headers = auth_headers(staff)

    created = client.post(
        "/api/posts",
        json={
            "organization_id": org.id,
            "title": "Backend Engineer",
            "description": "Build Python APIs",
            "requirements": ["Python", "PostgreSQL"],
            "location": "Remote",
            "employment_type": "Full-time",
            "category": "Software Engineering",
        },
        headers=headers,
    )
    assert created.status_code == 201
    post_id = created.get_json()["id"]

    pending = _queue("job", post_id)
    assert len(pending) == 1
    assert pending[0].reason == "job_created"

    assert process_refresh_queue()["processed"] == 1
    stored = JobEmbedding.query.filter_by(job_id=str(post_id)).one()
    assert "Job Title: Backend Engineer" in stored.job_content
    assert "Python" in stored.job_content
    assert stored.skills_required == "Python,PostgreSQL"
    assert _queue("job", post_id) == []

    # A view-count bump is not a content change and must not re-embed.
    post = db.session.get(Post, post_id)
    post.view_count = (post.view_count or 0) + 1
    db.session.commit()
    assert _queue("job", post_id) == []

    # A real edit queues another refresh; the stored text is rebuilt.
    updated = client.put(
        f"/api/posts/{post_id}",
        json={"title": "Staff Backend Engineer"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert len(_queue("job", post_id)) == 1
    assert process_refresh_queue()["processed"] == 1
    refreshed = JobEmbedding.query.filter_by(job_id=str(post_id)).one()
    assert "Staff Backend Engineer" in refreshed.job_content


def test_deleting_a_post_queues_a_job_refresh(make_org, fake_embeddings):
    org = make_org()
    post = _make_post(org)
    # Direct ORM creation does not go through the endpoint; model the queued
    # state so the delete hook is what is under test here.
    db.session.add(EmbeddingRefresh(
        entity_type="job", entity_id=str(post.id), reason="job_created"
    ))
    db.session.commit()

    post_id = post.id
    db.session.delete(post)
    db.session.commit()

    pending = _queue("job", post_id)
    assert pending and pending[0].reason == "job_deleted"
    # The job is gone, so the refresh is dropped rather than failing forever.
    assert process_refresh_queue()["dropped"] == 1
    assert _queue("job", post_id) == []


def test_provider_failure_backs_off_then_a_new_edit_retries(
    client, auth_headers, make_user, monkeypatch
):
    user = make_user()
    headers = auth_headers(user)
    created = client.post(
        "/api/profile/sections",
        json={"section_type": "about", "section_data": {"about": "Data person"}},
        headers=headers,
    )
    assert created.status_code == 201

    def _fail(self, text):
        raise RuntimeError("provider down")

    monkeypatch.setattr(RecommendationEmbedder, "embed_text", _fail)

    now = datetime.utcnow()
    first = process_refresh_queue(now=now)
    assert first["failed"] == 1
    row = _queue("profile", user.id)[0]
    assert row.attempts == 1
    assert "provider down" in row.last_error
    assert row.next_attempt_at > now

    # Not due yet: the next cycle leaves it alone.
    assert process_refresh_queue(now=now)["failed"] == 0
    assert db.session.get(EmbeddingRefresh, row.id).attempts == 1

    # Once due, it tries again and counts the second failure.
    later = row.next_attempt_at + timedelta(seconds=1)
    assert process_refresh_queue(now=later)["failed"] == 1
    db.session.expire_all()
    retried = db.session.get(EmbeddingRefresh, row.id)
    assert retried.attempts == 2
    assert retried.next_attempt_at > later

    # A fresh edit resets attempts/backoff and succeeds once the provider is back.
    dimensions = Config().EMBEDDING_DIMENSIONS
    monkeypatch.setattr(
        RecommendationEmbedder,
        "embed_text",
        lambda self, text: [0.01] * dimensions,
    )
    updated = client.post(
        "/api/profile/sections",
        json={"section_type": "about", "section_data": {"about": "Data and ML person"}},
        headers=headers,
    )
    assert updated.status_code == 200
    reset = _queue("profile", user.id)[0]
    assert reset.attempts == 0
    assert reset.last_error is None

    result = process_refresh_queue()
    assert result["processed"] == 1
    assert _queue("profile", user.id) == []
    stored = ProfileEmbedding.query.filter_by(user_id=str(user.id)).one()
    assert "Data and ML person" in stored.profile_content


def test_exhausted_rows_stop_retrying(make_user):
    user = make_user()
    now = datetime.utcnow()
    db.session.add(
        EmbeddingRefresh(
            entity_type="profile",
            entity_id=str(user.id),
            reason="profile_updated",
            requested_at=now - timedelta(hours=2),
            next_attempt_at=now - timedelta(hours=2),
            attempts=MAX_ATTEMPTS,
            last_error="provider down",
        )
    )
    db.session.commit()

    assert process_refresh_queue(now=now) == {
        "processed": 0,
        "dropped": 0,
        "failed": 0,
        "detail": "processed=0 dropped=0 failed=0",
    }


def test_missing_entities_are_dropped_without_calling_the_provider(
    make_user, fake_embeddings
):
    user = make_user()
    now = datetime.utcnow()
    db.session.add_all([
        EmbeddingRefresh(
            entity_type="profile",
            entity_id="99999999",
            requested_at=now,
            next_attempt_at=now,
        ),
        EmbeddingRefresh(
            entity_type="job",
            entity_id="99999999",
            requested_at=now,
            next_attempt_at=now,
        ),
        EmbeddingRefresh(
            entity_type="unknown",
            entity_id="1",
            requested_at=now,
            next_attempt_at=now,
        ),
    ])
    db.session.commit()

    result = process_refresh_queue(now=now)

    assert result["dropped"] == 3
    assert result["failed"] == 0
    assert EmbeddingRefresh.query.count() == 0
    assert fake_embeddings == []


def test_embedding_refresh_is_a_registered_scheduler_job(app, fake_embeddings):
    assert "embedding_refresh" in JOB_DEFINITIONS

    result = run_job(app, "embedding_refresh")

    assert result["status"] == "success"
