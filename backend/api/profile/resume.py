"""Resume builder support: the structured source of truth and PDF export.

One function (``resume_data``) shapes the user's profile rows into the resume
structure; the PDF renderer and a future HTML preview both consume it, so the
two views cannot drift.
"""

from io import BytesIO

from flask import jsonify, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required

from .. import api_bp
from ...extensions import db
from ...models import User
from ...utils.profile_data import assemble_profile_data
from ...utils.resume_pdf import DEFAULT_TEMPLATE, TEMPLATES, build_resume_pdf


def _date_range(start, end, current=False):
    start = str(start or "")[:10]
    end = "Present" if current else str(end or "")[:10]
    if start and end:
        return f"{start} – {end}"
    return start or end


def _entries(rows, heading_keys, meta_keys=()):
    entries = []
    for row in rows or []:
        heading = " - ".join(
            str(row.get(key)).strip()
            for key in heading_keys
            if row.get(key)
        )
        meta = " | ".join(
            str(row.get(key)).strip() for key in meta_keys if row.get(key)
        )
        entry = {
            "heading": heading,
            "meta": meta,
            "detail": row.get("description") or "",
        }
        entries.append(entry)
    return entries


def resume_data(user):
    """The structured resume for ``user``, from their current profile rows."""
    profile = assemble_profile_data(user)

    sections = []
    summary = profile["summary"] or profile["about"]
    if summary:
        sections.append({"title": "Summary", "entries": [{"detail": summary}]})

    experiences = []
    for row in profile["experiences"]:
        experiences.append({
            "heading": " - ".join(
                part for part in (row.get("title"), row.get("company")) if part
            ),
            "meta": " | ".join(
                part for part in (
                    _date_range(
                        row.get("start_date"), row.get("end_date"),
                        row.get("current_job"),
                    ),
                    row.get("location"),
                ) if part
            ),
            "detail": row.get("description") or "",
        })
    if experiences:
        sections.append({"title": "Experience", "entries": experiences})

    educations = [
        {
            "heading": " - ".join(
                part for part in (row.get("degree"), row.get("school")) if part
            ),
            "meta": " | ".join(
                part for part in (
                    _date_range(row.get("start_date"), row.get("end_date")),
                    row.get("field"),
                ) if part
            ),
        }
        for row in profile["educations"]
    ]
    if educations:
        sections.append({"title": "Education", "entries": educations})

    projects = _entries(profile["projects"], ("name",), ("url",))
    if projects:
        sections.append({"title": "Projects", "entries": projects})

    skills = [skill.get("name") for skill in profile["skills"] if skill.get("name")]
    if skills:
        sections.append({
            "title": "Skills",
            "entries": [{"detail": ", ".join(sorted(skills, key=str.lower))}],
        })

    certifications = _entries(profile["certifications"], ("name",), ("issuer",))
    if certifications:
        sections.append({"title": "Certifications", "entries": certifications})

    languages = [
        " - ".join(p for p in (row.get("name"), row.get("proficiency_level")) if p)
        for row in profile["languages"]
    ]
    languages = [line for line in languages if line]
    if languages:
        sections.append({
            "title": "Languages",
            "entries": [{"detail": ", ".join(languages)}],
        })

    return {
        "name": user.name or "",
        "headline": user.headline or "",
        "contact": [
            part for part in (user.email, user.phone, user.location,
                              user.linkedin, user.website)
            if part
        ],
        "sections": sections,
    }


@api_bp.route("/resume/preview", methods=["GET"])
@jwt_required()
def preview_resume():
    """The structured resume the export renders (the source of truth)."""
    user = db.session.get(User, int(get_jwt_identity()))
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify(resume_data(user)), 200


@api_bp.route("/resume/export", methods=["POST"])
@jwt_required()
def export_resume():
    """Render the caller's resume to PDF and return it as a download."""
    user = db.session.get(User, int(get_jwt_identity()))
    if not user:
        return jsonify({"error": "User not found"}), 404

    payload = request.get_json(silent=True) or {}
    template = payload.get("template") or DEFAULT_TEMPLATE
    if template not in TEMPLATES:
        return jsonify({
            "error": (
                "Unknown template. Choose one of: "
                + ", ".join(sorted(TEMPLATES))
            )
        }), 400

    pdf = build_resume_pdf(resume_data(user), template=template)
    stem = (user.name or "resume").strip().replace(" ", "-").lower() or "resume"
    return send_file(
        BytesIO(pdf),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{stem}-resume.pdf",
    )
