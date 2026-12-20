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
from ...models import ResumeSnapshot, User
from ...utils.profile_data import assemble_profile_data
from ...utils.resume_pdf import DEFAULT_TEMPLATE, TEMPLATES, build_resume_pdf

# Snapshots are a history, not an archive: keep the newest N per user.
MAX_SNAPSHOTS_PER_USER = 20


def _current_user():
    try:
        return db.session.get(User, int(get_jwt_identity()))
    except (TypeError, ValueError):
        return None


def _template_error(template):
    if template in TEMPLATES:
        return None
    return jsonify({
        "error": "Unknown template. Choose one of: " + ", ".join(sorted(TEMPLATES))
    }), 400


def _pdf_response(pdf, download_name):
    return send_file(
        BytesIO(pdf),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=download_name,
    )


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


def resume_text(resume):
    """Flatten the resume structure to plain text (for scoring or search)."""
    lines = [
        resume.get("name") or "",
        resume.get("headline") or "",
        " | ".join(resume.get("contact") or []),
    ]
    for section in resume.get("sections") or []:
        lines.append(section.get("title") or "")
        for entry in section.get("entries") or []:
            for key in ("heading", "meta", "detail"):
                if entry.get(key):
                    lines.append(str(entry[key]))
            lines.extend(str(bullet) for bullet in entry.get("bullets") or [])
    return "\n".join(line for line in lines if line)


@api_bp.route("/resume/preview", methods=["GET"])
@jwt_required()
def preview_resume():
    """The structured resume the export renders (the source of truth)."""
    user = _current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify(resume_data(user)), 200


@api_bp.route("/resume/export", methods=["POST"])
@jwt_required()
def export_resume():
    """Render the caller's resume to PDF and return it as a download."""
    user = _current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404

    payload = request.get_json(silent=True) or {}
    template = payload.get("template") or DEFAULT_TEMPLATE
    invalid = _template_error(template)
    if invalid:
        return invalid

    pdf = build_resume_pdf(resume_data(user), template=template)
    stem = (user.name or "resume").strip().replace(" ", "-").lower() or "resume"
    return _pdf_response(pdf, f"{stem}-resume.pdf")


def _owned_snapshot(snapshot_id):
    user = _current_user()
    if not user:
        return None
    return ResumeSnapshot.query.filter_by(
        id=snapshot_id, user_id=user.id
    ).first()


@api_bp.route("/resume/snapshots", methods=["POST"])
@jwt_required()
def create_resume_snapshot():
    """Save the resume as it is now; the newest MAX_SNAPSHOTS_PER_USER stay."""
    user = _current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404

    payload = request.get_json(silent=True) or {}
    template = payload.get("template") or DEFAULT_TEMPLATE
    invalid = _template_error(template)
    if invalid:
        return invalid

    from ...utils.security import sanitize_input

    snapshot = ResumeSnapshot(
        user_id=user.id,
        label=sanitize_input(
            str(payload.get("label") or ""), max_length=120
        ) or None,
        template=template,
        content=resume_data(user),
    )
    db.session.add(snapshot)
    db.session.flush()

    keep = [
        row.id
        for row in ResumeSnapshot.query
        .filter_by(user_id=user.id)
        .order_by(ResumeSnapshot.created_at.desc(), ResumeSnapshot.id.desc())
        .limit(MAX_SNAPSHOTS_PER_USER)
        .all()
    ]
    if keep:
        ResumeSnapshot.query.filter(
            ResumeSnapshot.user_id == user.id,
            ~ResumeSnapshot.id.in_(keep),
        ).delete(synchronize_session=False)

    db.session.commit()
    return jsonify(snapshot.to_meta()), 201


@api_bp.route("/resume/snapshots", methods=["GET"])
@jwt_required()
def list_resume_snapshots():
    user = _current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404
    rows = (
        ResumeSnapshot.query
        .filter_by(user_id=user.id)
        .order_by(ResumeSnapshot.created_at.desc(), ResumeSnapshot.id.desc())
        .limit(MAX_SNAPSHOTS_PER_USER)
        .all()
    )
    return jsonify([row.to_meta() for row in rows]), 200


@api_bp.route("/resume/snapshots/<int:snapshot_id>", methods=["GET"])
@jwt_required()
def get_resume_snapshot(snapshot_id):
    snapshot = _owned_snapshot(snapshot_id)
    if not snapshot:
        return jsonify({"error": "Snapshot not found"}), 404
    return jsonify(snapshot.to_dict()), 200


@api_bp.route("/resume/snapshots/<int:snapshot_id>", methods=["DELETE"])
@jwt_required()
def delete_resume_snapshot(snapshot_id):
    snapshot = _owned_snapshot(snapshot_id)
    if not snapshot:
        return jsonify({"error": "Snapshot not found"}), 404
    db.session.delete(snapshot)
    db.session.commit()
    return jsonify({"message": "Snapshot deleted"}), 200


@api_bp.route("/resume/snapshots/<int:snapshot_id>/export", methods=["POST"])
@jwt_required()
def export_resume_snapshot(snapshot_id):
    """Re-export an old version exactly as it was saved."""
    snapshot = _owned_snapshot(snapshot_id)
    if not snapshot:
        return jsonify({"error": "Snapshot not found"}), 404
    pdf = build_resume_pdf(snapshot.content or {}, template=snapshot.template)
    return _pdf_response(pdf, f"resume-v{snapshot.id}.pdf")
