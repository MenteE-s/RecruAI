from datetime import datetime
from backend.extensions import db
from backend.utils.timezone_utils import utc_iso

class Application(db.Model):
    __tablename__ = "applications"

    # One application per candidate per job, enforced by the database: the
    # route's existence check alone loses to two concurrent submits.
    __table_args__ = (
        db.UniqueConstraint("user_id", "post_id", name="uq_applications_user_post"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey("posts.id"), nullable=False)
    cover_letter = db.Column(db.Text, nullable=True)
    resume_url = db.Column(db.String(500), nullable=True)  # URL to uploaded resume
    status = db.Column(db.String(20), default="pending")  # pending, reviewed, accepted, rejected
    pipeline_stage = db.Column(db.String(50), default="applied")  # applied, screening, interview_scheduled, interview_completed, offer_extended, offer_accepted, hired, rejected
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    # Add onboarding status field
    onboarded = db.Column(db.Boolean, default=False)  # Track if candidate has been onboarded

    user = db.relationship("User", backref="applications")
    post = db.relationship("Post", backref="applications")

    def to_dict(self, post_counts=None):
        post_dict = None
        if self.post:
            # Batch the nested post's application count when the caller has it
            # (list endpoints); single-object callers fall back to one COUNT.
            count = post_counts.get(self.post_id) if post_counts else None
            post_dict = self.post.to_dict(application_count=count)
        return {
            "id": self.id,
            "user_id": self.user_id,
            "post_id": self.post_id,
            "cover_letter": self.cover_letter,
            "resume_url": self.resume_url,
            "status": self.status,
            "pipeline_stage": self.pipeline_stage,
            "applied_at": utc_iso(self.applied_at),
            "updated_at": utc_iso(self.updated_at),
            "onboarded": self.onboarded,  # Include in dict representation
            "user": {
                "id": self.user.id if self.user else None,
                "name": self.user.name if self.user else None,
                "email": self.user.email if self.user else None,
                "profile_picture": self.user.profile_picture if self.user else None,
                "headline": self.user.headline if self.user else None,
                "employment_status": self.user.employment_status if self.user else None,
            } if self.user else None,
            "post": post_dict,
        }