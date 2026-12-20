"""Pending embedding refreshes (J5).

Profile and job edits enqueue a row in the same transaction; the scheduler
worker drains the queue. One row per entity is kept (edits coalesce), so a
user filling in five sections still costs one embedding call.
"""

from datetime import datetime

from backend.extensions import db


class EmbeddingRefresh(db.Model):
    __tablename__ = "embedding_refresh_queue"
    __table_args__ = (
        db.Index(
            "ix_embedding_refresh_entity",
            "entity_type",
            "entity_id",
        ),
        db.Index(
            "ix_embedding_refresh_due",
            "next_attempt_at",
            "attempts",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    # "profile" or "job"; entity_id is the row id as text (embedding tables
    # key on text ids, so the queue matches them).
    entity_type = db.Column(db.String(20), nullable=False)
    entity_id = db.Column(db.String(255), nullable=False)
    organization_id = db.Column(db.String(255), nullable=True)

    reason = db.Column(db.String(64), nullable=True)
    requested_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    next_attempt_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    attempts = db.Column(db.Integer, default=0, nullable=False)
    last_error = db.Column(db.Text, nullable=True)

    def __repr__(self):
        return (
            f"<EmbeddingRefresh {self.entity_type}:{self.entity_id} "
            f"attempts={self.attempts}>"
        )
