"""Onboarding checklist: the first-run steps across the product.

One endpoint, computed from rows the user actually created - never from a
client flag, so the checklist cannot claim progress that did not happen.
Each step carries the deep link the UI should send the user to.

Individuals and organizations get different checklists: a recruiter's first
steps are posting a job and receiving an application, not saving one.
"""

from flask import jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from .. import api_bp
from ...extensions import db
from ...models import (
    Application,
    MockInterview,
    Organization,
    Post,
    ProfileSection,
    SavedJob,
    Skill,
    TeamMember,
    User,
)

# Ordered: the first unfinished step is the one to highlight.
INDIVIDUAL_STEPS = (
    ("verify_email", "Verify your email", "/settings"),
    ("profile_basics", "Add a headline or summary", "/in/profile"),
    ("first_skill", "Add your first skill", "/in/profile"),
    ("save_a_job", "Save a job you like", "/feed"),
    ("first_application", "Apply to your first job", "/feed"),
    ("first_practice", "Try a practice interview", "/in/coaching"),
)

ORGANIZATION_STEPS = (
    ("verify_email", "Verify your email", "/settings"),
    ("org_profile", "Complete your organization profile", "/settings"),
    ("first_job_post", "Post your first job", "/org/jobs"),
    ("invite_team", "Invite a teammate", "/org/team"),
    ("first_application", "Receive your first application", "/org/pipeline"),
)


def _individual_done(user):
    has_summary = (
        bool(user.headline)
        or ProfileSection.query.filter(
            ProfileSection.user_id == user.id,
            ProfileSection.section_type.in_(("about", "summary")),
        ).count() > 0
    )
    return {
        "verify_email": bool(user.email_verified),
        "profile_basics": has_summary,
        "first_skill": Skill.query.filter_by(user_id=user.id).count() > 0,
        "save_a_job": SavedJob.query.filter_by(user_id=user.id).count() > 0,
        "first_application": Application.query.filter_by(user_id=user.id).count() > 0,
        "first_practice": MockInterview.query.filter_by(user_id=user.id).count() > 0,
    }


def _organization_done(user):
    org = db.session.get(Organization, user.organization_id)
    post_ids = [
        row[0]
        for row in db.session.query(Post.id)
        .filter(Post.organization_id == user.organization_id)
        .all()
    ]
    return {
        "verify_email": bool(user.email_verified),
        "org_profile": bool(
            org and (org.description or org.profile_image or org.industry)
        ),
        "first_job_post": bool(post_ids),
        "invite_team": TeamMember.query.filter(
            TeamMember.organization_id == user.organization_id,
            TeamMember.user_id != user.id,
        ).count() > 0,
        "first_application": bool(post_ids)
        and Application.query.filter(Application.post_id.in_(post_ids)).count() > 0,
    }


@api_bp.route("/onboarding/progress", methods=["GET"])
@jwt_required()
def onboarding_progress():
    """Per-step completion for the signed-in user, plus the next step."""
    try:
        user = db.session.get(User, int(get_jwt_identity()))
    except (TypeError, ValueError):
        user = None
    if not user:
        return jsonify({"error": "User not found"}), 404

    is_org = user.role == "organization" and user.organization_id is not None
    done = _organization_done(user) if is_org else _individual_done(user)
    definitions = ORGANIZATION_STEPS if is_org else INDIVIDUAL_STEPS
    steps = [
        {"id": step_id, "label": label, "to": link, "done": done.get(step_id, False)}
        for step_id, label, link in definitions
    ]
    completed = sum(1 for step in steps if step["done"])
    next_step = next((step for step in steps if not step["done"]), None)
    return jsonify({
        "audience": "organization" if is_org else "individual",
        "steps": steps,
        "completed": completed,
        "total": len(steps),
        "all_done": next_step is None,
        "next_step": next_step,
    }), 200
