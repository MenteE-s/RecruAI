from datetime import datetime, timedelta

from backend.constants import DEFAULT_AI_TOKEN_ALLOWANCE, TRIAL_PERIOD_DAYS
from backend.extensions import db
from backend.utils.timezone_utils import utc_iso


class Organization(db.Model):
    __tablename__ = "organizations"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    website = db.Column(db.String(255), nullable=True)
    contact_email = db.Column(db.String(255), nullable=True)
    contact_name = db.Column(db.String(255), nullable=True)
    location = db.Column(db.String(255), nullable=True)
    company_size = db.Column(db.String(50), nullable=True)
    industry = db.Column(db.String(100), nullable=True)
    # Exact headcount, when known. `company_size` holds the public bracket
    # ("11-50"); this holds the real number for people who give one.
    employee_count = db.Column(db.Integer, nullable=True)
    founded_year = db.Column(db.Integer, nullable=True)
    company_type = db.Column(db.String(50), nullable=True)  # startup/public/private/nonprofit
    mission = db.Column(db.Text, nullable=True)
    vision = db.Column(db.Text, nullable=True)
    social_media_links = db.Column(db.Text, nullable=True)  # JSON string
    # profile and banner images
    profile_image = db.Column(db.String(500), nullable=True)
    banner_image = db.Column(db.String(500), nullable=True)
    # Visibility controls (page manager -> Visibility)
    is_public = db.Column(db.Boolean, nullable=False, default=True)
    accepting_applications = db.Column(db.Boolean, nullable=False, default=True)
    show_public_stats = db.Column(db.Boolean, nullable=False, default=True)
    # organization's preferred timezone (e.g., 'Asia/Karachi', 'America/New_York')
    timezone = db.Column(db.String(50), nullable=True, default="UTC")
    # Page URL: /org/<slug>. Derived from the name once at creation and then
    # fixed, so renaming the company can't break shared links.
    slug = db.Column(db.String(60), nullable=True, unique=True, index=True)
    # Subscription fields
    subscription_status = db.Column(db.String(20), nullable=True, default="trial")  # 'trial', 'active', 'expired', 'cancelled'
    trial_start_date = db.Column(db.DateTime, nullable=True, default=datetime.utcnow)
    paid_plan = db.Column(db.Boolean, nullable=True, default=False)
    interviews_used = db.Column(db.Integer, nullable=True, default=0)
    tokens_used = db.Column(db.Integer, nullable=True, default=0)
    token_allowance = db.Column(
        db.Integer,
        nullable=False,
        default=DEFAULT_AI_TOKEN_ALLOWANCE,
        server_default=str(DEFAULT_AI_TOKEN_ALLOWANCE),
    )
    plan = db.Column(db.String(32), nullable=False, default="free", server_default="free")
    feature_overrides = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.Index(
            "ix_organizations_subscription_trial_start",
            "subscription_status",
            "trial_start_date",
        ),
        # Substring search over company fields (see the users trigram indexes).
        db.Index("ix_organizations_name_trgm", "name", postgresql_using="gin",
                 postgresql_ops={"name": "gin_trgm_ops"}),
        db.Index("ix_organizations_industry_trgm", "industry",
                 postgresql_using="gin",
                 postgresql_ops={"industry": "gin_trgm_ops"}),
        db.Index("ix_organizations_location_trgm", "location",
                 postgresql_using="gin",
                 postgresql_ops={"location": "gin_trgm_ops"}),
    )

    users = db.relationship("User", back_populates="organization", foreign_keys="User.organization_id")
    posts = db.relationship("Post", back_populates="organization", cascade="all, delete-orphan")
    team_members = db.relationship("TeamMember", back_populates="organization", cascade="all, delete-orphan")
    invitations = db.relationship("OrganizationInvitation", back_populates="organization", cascade="all, delete-orphan")

    def to_dict(self):
        import json
        social_links = []
        if self.social_media_links:
            try:
                social_links = json.loads(self.social_media_links)
                if not isinstance(social_links, list):
                    social_links = []
            except (json.JSONDecodeError, TypeError):
                social_links = []
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "website": self.website,
            "contact_email": self.contact_email,
            "contact_name": self.contact_name,
            "location": self.location,
            "company_size": self.company_size,
            "industry": self.industry,
            "employee_count": self.employee_count,
            "founded_year": self.founded_year,
            "company_type": self.company_type,
            "mission": self.mission,
            "vision": self.vision,
            "social_media_links": social_links,
            "profile_image": self.profile_image,
            "banner_image": self.banner_image,
            "is_public": bool(self.is_public),
            "accepting_applications": bool(self.accepting_applications),
            "show_public_stats": bool(self.show_public_stats),
            "timezone": self.timezone or "UTC",
            "subscription_status": self.get_subscription_status(),
            "plan": self.plan,
            "feature_overrides": self.feature_override_list(),
            "created_at": utc_iso(self.created_at),
        }

    def to_public_dict(self):
        """Public-safe org summary for job boards and directories.

        Excludes contact_email/contact_name so public listings cannot be
        harvested for spam. Use to_dict() only in manager/auth contexts.
        """
        d = self.to_dict()
        d.pop("contact_email", None)
        d.pop("contact_name", None)
        return d

    # Subscription methods
    def is_trial_active(self) -> bool:
        """Check if organization is still in its 30-day trial period."""
        if self.subscription_status != "trial":
            return False

        if not self.trial_start_date:
            return False

        trial_end = self.trial_start_date + timedelta(days=TRIAL_PERIOD_DAYS)
        return datetime.utcnow() < trial_end

    def is_subscription_active(self) -> bool:
        """Check if organization has active subscription"""
        return self.subscription_status == "active" and self.paid_plan

    def can_schedule_interview(self) -> bool:
        """Check if organization can schedule more interviews (5 limit during trial)"""
        if self.is_subscription_active():
            return True

        if self.is_trial_active():
            # During trial, allow up to 5 interviews
            return (self.interviews_used or 0) < 5

        # Trial expired - no more interviews
        return False

    def feature_override_list(self):
        import json

        if not self.feature_overrides:
            return []
        try:
            value = json.loads(self.feature_overrides)
        except (ValueError, TypeError):
            return []
        return value if isinstance(value, list) else []

    def can_access_feature(self, feature: str) -> bool:
        """Check if organization can access a specific feature based on subscription"""
        if feature in self.feature_override_list():
            return True
        if self.is_subscription_active():
            return True

        if self.is_trial_active():
            # During trial, allow access to all features
            return True

        try:
            from .plan import Plan

            plan = Plan.query.filter_by(slug=self.plan or "free", scope="organization", is_active=True).first()
            if plan is not None:
                return feature in plan.feature_list()
        except Exception:
            pass

        # Trial expired - restrict features
        basic_features = ["profile_management", "job_posting", "basic_matching"]
        return feature in basic_features

    def track_interview_usage(self):
        """Track interview usage for organizations"""
        if self.interviews_used is None:
            self.interviews_used = 0
        self.interviews_used += 1
        db.session.commit()

    def track_token_usage(self, provider: str, model: str, tokens: int, operation_type: str):
        """Track token usage for billing/analytics"""
        from backend.models.token_usage import TokenUsage
        from sqlalchemy import text

        # Create token usage record
        usage = TokenUsage(
            organization_id=self.id,
            provider=provider,
            model=model,
            tokens_used=tokens,
            operation_type=operation_type
        )
        db.session.add(usage)

        # Increment via raw SQL to avoid session-mismatch issues
        db.session.execute(
            text("UPDATE organizations SET tokens_used = COALESCE(tokens_used, 0) + :t WHERE id = :id"),
            {"t": tokens, "id": self.id}
        )

        db.session.commit()

    def get_subscription_status(self) -> dict:
        """Get comprehensive subscription status"""
        trial_end = (
            self.trial_start_date + timedelta(days=TRIAL_PERIOD_DAYS)
            if self.trial_start_date else None
        )
        return {
            "status": self.subscription_status,
            "is_trial_active": self.is_trial_active(),
            "is_paid_active": self.is_subscription_active(),
            "trial_start_date": utc_iso(self.trial_start_date),
            "trial_end_date": utc_iso(trial_end),
            "paid_plan": self.paid_plan,
            "tokens_used": self.tokens_used or 0,
            "interviews_used": self.interviews_used or 0,
            "interviews_remaining": max(0, 5 - (self.interviews_used or 0)) if self.is_trial_active() else 0,
            "can_schedule_interview": self.can_schedule_interview(),
            "features_accessible": ["all"] if (self.is_subscription_active() or self.is_trial_active()) else ["basic"]
        }