"""CV scoring endpoint: the deterministic report for the caller's profile.

No model call. The score is computed by code from text the user already has,
so the endpoint is cheap, reproducible and safe to call on every edit.
"""

from flask import jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from .. import api_bp
from ...extensions import db
from ...models import User
from ...utils.cv_scoring import score_cv
from .resume import resume_data, resume_text

MAX_CV_CHARS = 50_000
MAX_JD_CHARS = 20_000


def _current_user():
    try:
        return db.session.get(User, int(get_jwt_identity()))
    except (TypeError, ValueError):
        return None


@api_bp.route("/cv/score", methods=["POST"])
@jwt_required()
def score_cv_report():
    """Score the caller's resume, or pasted CV text, against an optional job.

    Body (all optional): ``{"cv_text": str, "job_description": str}``.
    Without ``cv_text`` the caller's current profile is scored.
    """
    user = _current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404

    payload = request.get_json(silent=True) or {}

    cv_text = payload.get("cv_text")
    if cv_text is None:
        cv_text = resume_text(resume_data(user))
    else:
        cv_text = str(cv_text)
        if len(cv_text) > MAX_CV_CHARS:
            return jsonify({
                "error": f"cv_text is limited to {MAX_CV_CHARS} characters"
            }), 400

    job_description = payload.get("job_description")
    if job_description is not None:
        job_description = str(job_description)
        if len(job_description) > MAX_JD_CHARS:
            return jsonify({
                "error": (
                    f"job_description is limited to {MAX_JD_CHARS} characters"
                )
            }), 400
        job_description = job_description.strip() or None

    return jsonify(score_cv(cv_text, job_description)), 200
