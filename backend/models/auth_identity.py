"""External identity providers linked to a user (currently Google sign-in).

Kept separate from ``users`` so one account can later hold several providers
(password, Google, Apple...) and unlinking never touches the password hash.
"""

from datetime import datetime

from backend.extensions import db


class AuthIdentity(db.Model):
    __tablename__ = "auth_identities"
    __table_args__ = (
        db.UniqueConstraint(
            "provider", "provider_user_id", name="uq_auth_identity_provider_user"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # 'google' for now; the column exists so Apple/GitHub can reuse the table.
    provider = db.Column(db.String(32), nullable=False)
    # The provider's stable subject id (Google's `sub`) - never the email,
    # which users can change at the provider.
    provider_user_id = db.Column(db.String(255), nullable=False)
    # Email at link time, kept for auditing only.
    email = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    last_login_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship(
        "User",
        backref=db.backref(
            "auth_identities", cascade="all, delete-orphan", passive_deletes=True
        ),
    )

    def __repr__(self):
        return (
            f"<AuthIdentity {self.provider}:{self.provider_user_id[:12]} "
            f"user={self.user_id}>"
        )
