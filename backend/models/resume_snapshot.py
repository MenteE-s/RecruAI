from datetime import datetime

from ..extensions import db
from ..utils.timezone_utils import utc_iso


class ResumeSnapshot(db.Model):
    """A saved version of a user's resume.

    The content is the structured resume (the same dict the PDF renderer and
    the preview consume), so a snapshot can be re-exported exactly as it was
    even after the profile rows behind it change.
    """

    __tablename__ = "resume_snapshots"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    label = db.Column(db.String(120), nullable=True)
    template = db.Column(db.String(30), nullable=False, default="modern")
    content = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    user = db.relationship("User", backref="resume_snapshots")

    def to_meta(self):
        """List view: no content, so a versions list stays cheap."""
        return {
            "id": self.id,
            "label": self.label,
            "template": self.template,
            "created_at": utc_iso(self.created_at),
        }

    def to_dict(self):
        return {**self.to_meta(), "content": self.content}
