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
from ...utils.security import check_file_security
from .resume import resume_data, resume_text

MAX_CV_CHARS = 50_000
MAX_JD_CHARS = 20_000
MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 20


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


def _extract_pdf_text(data):
    """Text of the first MAX_PDF_PAGES pages, or "" when unreadable."""
    from io import BytesIO

    from pypdf import PdfReader

    reader = PdfReader(BytesIO(data))
    pages = reader.pages[:MAX_PDF_PAGES]
    return "\n".join((page.extract_text() or "") for page in pages).strip()


@api_bp.route("/cv/analyze", methods=["POST"])
@jwt_required()
def analyze_cv_document():
    """Score an uploaded CV PDF, optionally against a job description.

    Nothing is stored: the bytes are parsed in memory and discarded, so
    there is no copy to leak or to expire. The filename is client-controlled,
    so the PDF magic bytes are checked before the parser sees the data.
    """
    user = _current_user()
    if not user:
        return jsonify({"error": "User not found"}), 404

    file = request.files.get("file")
    if file is None or not file.filename:
        return jsonify({"error": "No file provided"}), 400

    data = file.read(MAX_PDF_BYTES + 1)
    if len(data) > MAX_PDF_BYTES:
        return jsonify({
            "error": f"File is too large. Maximum size is {MAX_PDF_BYTES // (1024 * 1024)}MB"
        }), 400
    ok, error = check_file_security(file.filename, len(data))
    if not ok:
        return jsonify({"error": error}), 400
    if not data.startswith(b"%PDF-"):
        return jsonify({"error": "Only PDF documents are supported"}), 400

    try:
        text = _extract_pdf_text(data)
    except Exception:  # noqa: BLE001 - a malformed PDF is a 400, never a 500
        return jsonify({"error": "Could not read that PDF"}), 400
    if not text:
        return jsonify({
            "error": "No text found in the PDF. Is it a scanned image?"
        }), 422

    job_description = (request.form.get("job_description") or "").strip() or None
    if job_description and len(job_description) > MAX_JD_CHARS:
        return jsonify({
            "error": f"job_description is limited to {MAX_JD_CHARS} characters"
        }), 400

    report = score_cv(text[:MAX_CV_CHARS], job_description)
    report["extracted_chars"] = len(text)
    return jsonify(report), 200
