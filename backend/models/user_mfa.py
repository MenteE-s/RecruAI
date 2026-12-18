"""TOTP second factor for one account.

The seed is encrypted at rest (utils/secret_box.py), never returned after the
setup call. Recovery codes are stored only as peppered hashes; each one is
single-use.
"""

from datetime import datetime

from backend.extensions import db


class UserMFA(db.Model):
    __tablename__ = "user_mfa"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    secret_enc = db.Column(db.Text, nullable=False)
    enabled = db.Column(db.Boolean, nullable=False, default=False)
    # JSON list of hash_recovery_code() values.
    recovery_codes_hash = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    confirmed_at = db.Column(db.DateTime, nullable=True)
    last_used_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User", backref=db.backref("mfa", uselist=False))

    def __repr__(self):
        return f"<UserMFA user={self.user_id} enabled={self.enabled}>"
