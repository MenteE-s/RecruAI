"""The whole profile in one round trip.

The individual profile page used to fan out to twenty section endpoints -
twenty requests, twenty JWT decodes, twenty auth checks. This returns the same
data once, with a weak ETag so an unchanged profile costs a 304.

Still twenty SQL queries: the win is the request/auth overhead and the frontend
waterfall, not the database. Folding the selects into fewer queries is a
separate, measurable change (see the matching/eval work).
"""

import hashlib

from flask import jsonify, make_response, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from .. import api_bp
from ...extensions import db
from ...models import (
    Award,
    Certification,
    Conference,
    CourseTraining,
    Education,
    Experience,
    HobbyInterest,
    KeyAchievement,
    Language,
    License,
    Patent,
    ProfessionalMembership,
    ProfileSection,
    Project,
    Publication,
    Reference,
    Skill,
    SocialMediaLink,
    SpeakingEngagement,
    User,
    VolunteerExperience,
)

# (payload key, model), in the order the frontend reads them.
PROFILE_COLLECTIONS = (
    ("sections", ProfileSection),
    ("experiences", Experience),
    ("educations", Education),
    ("skills", Skill),
    ("projects", Project),
    ("publications", Publication),
    ("awards", Award),
    ("certifications", Certification),
    ("languages", Language),
    ("volunteer_experiences", VolunteerExperience),
    ("references", Reference),
    ("hobby_interests", HobbyInterest),
    ("professional_memberships", ProfessionalMembership),
    ("patents", Patent),
    ("course_trainings", CourseTraining),
    ("social_media_links", SocialMediaLink),
    ("key_achievements", KeyAchievement),
    ("conferences", Conference),
    ("speaking_engagements", SpeakingEngagement),
    ("licenses", License),
)


def _me():
    try:
        return db.session.get(User, int(get_jwt_identity()))
    except (TypeError, ValueError):
        return None


def _etag(user, collections):
    """Weak ETag from per-collection count + newest timestamp.

    Cheap and stable: any insert, delete or update that bumps updated_at
    changes it, and an untouched profile always hashes the same.
    """
    parts = [str(user.id)]
    for key, rows in collections.items():
        latest = max(
            (row.updated_at for row in rows if getattr(row, "updated_at", None)),
            default=None,
        )
        parts.append(f"{key}:{len(rows)}:{latest.isoformat() if latest else '-'}")
    digest = hashlib.sha256("|".join(parts).encode()).hexdigest()[:32]
    return f'W/"{digest}"'


@api_bp.route("/profile/me", methods=["GET"])
@jwt_required()
def get_my_profile():
    user = _me()
    if not user:
        return jsonify({"error": "User not found"}), 404

    collections = {
        key: model.query.filter_by(user_id=user.id).order_by(model.id.asc()).all()
        for key, model in PROFILE_COLLECTIONS
    }
    etag = _etag(user, collections)
    if request.headers.get("If-None-Match") == etag:
        return "", 304, {"ETag": etag, "Cache-Control": "private, no-cache"}

    payload = {
        key: [row.to_dict() for row in rows] for key, rows in collections.items()
    }
    response = make_response(jsonify(payload), 200)
    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = "private, no-cache"
    return response
