"""Onboarding checklist: the first-run steps across the product.

One endpoint, computed from rows the user actually created - never from a
client flag, so the checklist cannot claim progress that did not happen.
Each step carries the deep link the UI should send the user to.
"""

from flask import jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from .. import api_bp
from ...extensions import db
from ...models import (
    Application,
    MockInterview,
    ProfileSection,
    SavedJob,
    Skill,
    User,
)

# Ordered: the first unfinished step is the one to highlight.
STEPS = (
    ("verify_email", "Verify your email", "/settings"),
    ("profile_basics", "Add a headline or summary", "/in/profile"),
    ("first_skill", "Add your first skill", "/in/profile"),
    ("save_a_job", "Save a job you like", "/feed"),
    ("first_application", "Apply to your first job", "/feed"),
    ("first_practice", "Try a practice interview", "/in/coaching"),
)


def _done(user):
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

    done = _done(user)
    steps = [
        {"id": step_id, "label": label, "to": link, "done": done[step_id]}
        for step_id, label, link in STEPS
    ]
    completed = sum(1 for step in steps if step["done"])
    next_step = next((step for step in steps if not step["done"]), None)
    return jsonify({
        "steps": steps,
        "completed": completed,
        "total": len(steps),
        "all_done": next_step is None,
        "next_step": next_step,
    }), 200
