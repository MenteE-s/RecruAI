"""Retired public profile handles.

When someone changes their /in/<slug>, the old slug keeps resolving to them
(shared links, business cards) and is never handed to another account. One row
per retired slug; reclaiming it yourself deletes the row.
"""

from datetime import datetime

from backend.extensions import db


class ProfileSlugHistory(db.Model):
    __tablename__ = "profile_slug_history"
    __table_args__ = (
        db.UniqueConstraint("slug", name="uq_profile_slug_history_slug"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    slug = db.Column(db.String(30), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", backref=db.backref("slug_history", lazy="dynamic"))

    def __repr__(self):
        return f"<ProfileSlugHistory {self.slug} -> user={self.user_id}>"
