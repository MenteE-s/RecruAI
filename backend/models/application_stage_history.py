"""Append-only audit trail of application status/stage changes.

Who moved an application, from where to where, and from which surface
(recruiter pipeline, candidate withdraw, system). History rows are never
updated or deleted; deleting an application cascades them.
"""

from datetime import datetime

from backend.extensions import db
from backend.utils.timezone_utils import utc_iso


class ApplicationStageHistory(db.Model):
    __tablename__ = "application_stage_history"

    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(
        db.Integer,
        db.ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_status = db.Column(db.String(20), nullable=True)
    to_status = db.Column(db.String(20), nullable=True)
    from_stage = db.Column(db.String(50), nullable=True)
    to_stage = db.Column(db.String(50), nullable=True)
    # SET NULL so deleting a user never erases the history row.
    changed_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    source = db.Column(db.String(20), nullable=False, default="org")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    application = db.relationship(
        "Application",
        backref=db.backref(
            "stage_history", cascade="all, delete-orphan", passive_deletes=True
        ),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "application_id": self.application_id,
            "from_status": self.from_status,
            "to_status": self.to_status,
            "from_stage": self.from_stage,
            "to_stage": self.to_stage,
            "changed_by_user_id": self.changed_by_user_id,
            "source": self.source,
            "created_at": utc_iso(self.created_at),
        }

    def __repr__(self):
        return (
            f"<ApplicationStageHistory app={self.application_id} "
            f"{self.from_stage}->{self.to_stage}>"
        )
