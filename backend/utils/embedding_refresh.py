"""Embedding lifecycle: keep recommendation vectors in step with edits (J5).

Editing profile content or a job posting enqueues one ``EmbeddingRefresh`` row
in the same transaction (coalesced per entity). The scheduler job
``embedding_refresh`` drains due rows, rebuilds the embedding text from the
current rows, and stores the vector. Saves no longer call the embedding
provider inline, so a slow provider cannot hold a request open and every
profile endpoint (not just sections) feeds the same pipeline.

Failures back off exponentially and are skipped once ``MAX_ATTEMPTS`` is
reached; the next edit resets the row and retries. Rows whose entity is gone
(deleted user or job) are dropped. The account purge removes a user's queued
profile rows.
"""

from datetime import datetime, timedelta
import json
import logging

from sqlalchemy import event, inspect

from ..extensions import db
from ..models import EmbeddingRefresh

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 5
BACKOFF_BASE_SECONDS = 300
BACKOFF_MAX_SECONDS = 3600
# Not part of the embedded text (slug is fixed at creation, views/updated_at
# churn for reasons unrelated to content).
JOB_IGNORED_ATTRS = {"view_count", "updated_at", "search_vector", "slug"}

_hook_state = {"registered": False, "models": None}


def _tracked_models():
    """Models whose writes change profile or job embedding text."""
    if _hook_state["models"] is None:
        from ..models import (
            Award,
            Certification,
            CourseTraining,
            Education,
            Experience,
            KeyAchievement,
            Language,
            Patent,
            Post,
            ProfessionalMembership,
            ProfileSection,
            Project,
            Publication,
            Skill,
            VolunteerExperience,
        )

        profile = (
            Award,
            Certification,
            CourseTraining,
            Education,
            Experience,
            KeyAchievement,
            Language,
            Patent,
            ProfessionalMembership,
            ProfileSection,
            Project,
            Publication,
            Skill,
            VolunteerExperience,
        )
        _hook_state["models"] = (profile, Post)
    return _hook_state["models"]


def enqueue_refresh(
    session, entity_type, entity_id, reason=None, organization_id=None, now=None
):
    """Queue (or coalesce) one embedding refresh inside the caller's transaction."""
    if entity_id is None:
        return
    entity_id = str(entity_id)
    now = now or datetime.utcnow()

    # Already pending in this session (not flushed yet)?
    for obj in session.new:
        if (
            isinstance(obj, EmbeddingRefresh)
            and obj.entity_type == entity_type
            and obj.entity_id == entity_id
        ):
            obj.reason = reason or obj.reason
            obj.requested_at = now
            obj.next_attempt_at = now
            obj.attempts = 0
            obj.last_error = None
            if organization_id is not None:
                obj.organization_id = organization_id
            return obj

    with session.no_autoflush:
        row = (
            session.query(EmbeddingRefresh)
            .filter_by(entity_type=entity_type, entity_id=entity_id)
            .order_by(EmbeddingRefresh.id.asc())
            .first()
        )
    if row is None:
        row = EmbeddingRefresh(
            entity_type=entity_type,
            entity_id=entity_id,
            organization_id=organization_id,
            reason=reason,
            requested_at=now,
            next_attempt_at=now,
            attempts=0,
        )
        session.add(row)
        return row

    row.reason = reason or row.reason
    row.requested_at = now
    row.next_attempt_at = now
    row.attempts = 0
    row.last_error = None
    if organization_id is not None:
        row.organization_id = organization_id
    return row


def _before_flush(session, flush_context, instances):
    if session.info.get("_embedding_refresh_hook"):
        return
    profile_models, post_model = _tracked_models()
    from ..models import User

    pending = {}

    def note(entity_type, entity_id, reason, organization_id=None):
        if entity_id is None:
            return
        pending[(entity_type, str(entity_id))] = (reason, organization_id)

    for obj in session.new:
        if isinstance(obj, profile_models):
            note("profile", getattr(obj, "user_id", None), "profile_created")

    for obj in session.dirty:
        if not session.is_modified(obj):
            continue
        if isinstance(obj, profile_models):
            note("profile", getattr(obj, "user_id", None), "profile_updated")
        elif isinstance(obj, post_model):
            changed = {
                attr.key for attr in inspect(obj).attrs if attr.history.has_changes()
            }
            if changed - JOB_IGNORED_ATTRS:
                note(
                    "job",
                    obj.id,
                    "job_updated",
                    str(obj.organization_id) if obj.organization_id is not None else None,
                )
        elif isinstance(obj, User):
            if inspect(obj).attrs.name.history.has_changes():
                note("profile", obj.id, "name_updated")

    for obj in session.deleted:
        if isinstance(obj, profile_models):
            note("profile", getattr(obj, "user_id", None), "profile_deleted")
        elif isinstance(obj, post_model):
            note(
                "job",
                obj.id,
                "job_deleted",
                str(obj.organization_id) if obj.organization_id is not None else None,
            )

    if not pending:
        return

    session.info["_embedding_refresh_hook"] = True
    try:
        for (entity_type, entity_id), (reason, organization_id) in pending.items():
            enqueue_refresh(
                session,
                entity_type,
                entity_id,
                reason=reason,
                organization_id=organization_id,
            )
    finally:
        session.info["_embedding_refresh_hook"] = False


def register_embedding_refresh_hooks():
    """Install the flush listener once per process.

    New job posts have no id before the INSERT, so the post creation endpoint
    calls ``enqueue_refresh`` explicitly after its ``flush()``; updates and
    deletes are caught here.
    """
    if _hook_state["registered"]:
        return
    from sqlalchemy.orm import Session

    event.listen(Session, "before_flush", _before_flush)
    _hook_state["registered"] = True


def _get_supervisor():
    from sqlalchemy.orm import sessionmaker

    from ..recommendations.tools.supervisor import RecommendationSupervisor

    supervisor = RecommendationSupervisor()
    supervisor.db_engine = db.engine
    supervisor._session_factory = sessionmaker(bind=db.engine)
    supervisor.retriever.db_engine = db.engine
    supervisor.retriever._session_factory = sessionmaker(bind=db.engine)
    return supervisor


def _job_data_from_post(post):
    requirements = []
    if post.requirements:
        try:
            parsed = json.loads(post.requirements)
        except (TypeError, ValueError):
            parsed = []
        if isinstance(parsed, list):
            requirements = [str(item) for item in parsed if item]
    organization = post.organization
    return {
        "title": post.title or "",
        "company_name": organization.name if organization else "",
        "description": post.description or "",
        "requirements": "; ".join(requirements),
        "skills": requirements,
        "location": post.location or "",
        "job_type": post.employment_type or "",
        "industry": post.category or "",
        "experience_required": 0,
    }


def _refresh_profile(user_id):
    """Rebuild a user's profile embedding from current rows.

    Returns ``"ok"`` after storing the vector, or ``"gone"`` when the user no
    longer exists (or has no profile text worth embedding).
    """
    from ..models import ProfileEmbedding, User
    from .profile_data import assemble_profile_data

    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return "gone"
    user = db.session.get(User, uid)
    if user is None or user.deleted_at is not None:
        return "gone"

    profile_data = assemble_profile_data(user)
    supervisor = _get_supervisor()
    profile_text = supervisor.embedder.embed_profile(profile_data)
    if not (profile_text or "").strip():
        return "gone"
    embedding = supervisor.embedder.embed_text(profile_text)

    organization_id = (
        str(user.organization_id) if user.organization_id is not None else None
    )
    skills_count = len(profile_data.get("skills", []))
    experience_years = supervisor._calculate_experience_years(
        profile_data.get("experiences", [])
    )
    education_level = supervisor._get_highest_education(
        profile_data.get("educations", [])
    )

    existing = ProfileEmbedding.query.filter_by(user_id=str(user.id)).first()
    if existing is None:
        db.session.add(
            ProfileEmbedding(
                user_id=str(user.id),
                organization_id=organization_id,
                profile_content=profile_text,
                embedding=embedding,
                skills_count=skills_count,
                experience_years=experience_years,
                education_level=education_level,
            )
        )
    else:
        existing.profile_content = profile_text
        existing.embedding = embedding
        existing.organization_id = organization_id
        existing.skills_count = skills_count
        existing.experience_years = experience_years
        existing.education_level = education_level
    return "ok"


def _refresh_job(job_id):
    from ..models import JobEmbedding, Post

    try:
        post_id = int(job_id)
    except (TypeError, ValueError):
        return "gone"
    post = db.session.get(Post, post_id)
    if post is None:
        return "gone"

    job_data = _job_data_from_post(post)
    supervisor = _get_supervisor()
    job_text = supervisor.embedder.embed_job(job_data)
    if not (job_text or "").strip():
        return "gone"
    embedding = supervisor.embedder.embed_text(job_text)

    organization_id = (
        str(post.organization_id) if post.organization_id is not None else None
    )
    skills_required = ",".join(job_data.get("skills", []))
    existing = JobEmbedding.query.filter_by(job_id=str(post.id)).first()
    if existing is None:
        db.session.add(
            JobEmbedding(
                job_id=str(post.id),
                organization_id=organization_id,
                job_content=job_text,
                embedding=embedding,
                job_title=job_data["title"],
                industry=job_data["industry"],
                experience_required=job_data["experience_required"],
                skills_required=skills_required,
            )
        )
    else:
        existing.job_content = job_text
        existing.embedding = embedding
        existing.organization_id = organization_id
        existing.job_title = job_data["title"]
        existing.industry = job_data["industry"]
        existing.experience_required = job_data["experience_required"]
        existing.skills_required = skills_required
    return "ok"


def _refresh_entity(entity_type, entity_id):
    if entity_type == "profile":
        return _refresh_profile(entity_id)
    if entity_type == "job":
        return _refresh_job(entity_id)
    logger.warning("dropping embedding refresh for unknown entity type %r", entity_type)
    return "gone"


def process_refresh_queue(batch_size=50, now=None):
    """Drain due refresh rows. Safe to run repeatedly; one call is one cycle."""
    now = now or datetime.utcnow()
    rows = (
        EmbeddingRefresh.query
        .filter(
            EmbeddingRefresh.next_attempt_at <= now,
            EmbeddingRefresh.attempts < MAX_ATTEMPTS,
        )
        .order_by(EmbeddingRefresh.next_attempt_at.asc(), EmbeddingRefresh.id.asc())
        .limit(batch_size)
        .all()
    )
    # Capture scalars up front: commits below expire ORM instances.
    snapshots = [
        (row.id, row.entity_type, row.entity_id, row.requested_at or now)
        for row in rows
    ]

    processed = 0
    dropped = 0
    failed = 0

    for row_id, entity_type, entity_id, requested_at in snapshots:
        try:
            # Savepoint around the attempt: a failed provider call or write
            # rolls back only this entity, not the rest of the queue/database
            # work in the surrounding transaction.
            with db.session.begin_nested():
                outcome = _refresh_entity(entity_type, entity_id)
        except Exception as exc:  # noqa: BLE001 — one bad entity must not stop the batch
            row = db.session.get(EmbeddingRefresh, row_id)
            if row is None:
                continue
            if row.requested_at and row.requested_at > requested_at:
                # A newer edit reset the row while this attempt was running.
                continue
            row.attempts = (row.attempts or 0) + 1
            row.last_error = str(exc)[:1000]
            delay = min(
                BACKOFF_BASE_SECONDS * (2 ** (row.attempts - 1)),
                BACKOFF_MAX_SECONDS,
            )
            row.next_attempt_at = now + timedelta(seconds=delay)
            db.session.commit()
            logger.warning(
                "embedding refresh failed for %s:%s (attempt %s/%s): %s",
                entity_type,
                entity_id,
                row.attempts,
                MAX_ATTEMPTS,
                exc,
            )
            failed += 1
            continue

        # Done (or the entity is gone): drop requests no newer than the one we
        # just handled. An edit made while the provider call was in flight
        # updated requested_at and stays queued for the next cycle.
        deleted = (
            EmbeddingRefresh.query
            .filter(
                EmbeddingRefresh.entity_type == entity_type,
                EmbeddingRefresh.entity_id == entity_id,
                EmbeddingRefresh.requested_at <= requested_at,
            )
            .delete(synchronize_session=False)
        )
        db.session.commit()
        if outcome == "gone":
            dropped += 1
        else:
            processed += 1

    return {
        "processed": processed,
        "dropped": dropped,
        "failed": failed,
        "detail": f"processed={processed} dropped={dropped} failed={failed}",
    }


def purge_exhausted(older_than_days=7, now=None):
    """Delete queue rows that used up their attempts long ago."""
    cutoff = (now or datetime.utcnow()) - timedelta(days=older_than_days)
    return (
        EmbeddingRefresh.query
        .filter(
            EmbeddingRefresh.attempts >= MAX_ATTEMPTS,
            EmbeddingRefresh.requested_at < cutoff,
        )
        .delete(synchronize_session=False)
    )
