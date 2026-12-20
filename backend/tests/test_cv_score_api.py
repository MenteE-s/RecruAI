"""CV score endpoint: the deterministic report over the caller's profile."""

import io

from reportlab.pdfgen import canvas

from backend.extensions import db
from backend.models import Skill


def _score(client, headers, **body):
    return client.post("/api/cv/score", json=body, headers=headers)


def _cv_pdf(lines):
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    y = 800
    for line in lines:
        pdf.drawString(72, y, line)
        y -= 18
    pdf.save()
    return buffer.getvalue()


def _upload(client, headers, data, filename="cv.pdf"):
    return client.post(
        "/api/cv/analyze",
        data={"file": (io.BytesIO(data), filename)},
        content_type="multipart/form-data",
        headers=headers,
    )


def test_score_requires_auth(client):
    assert client.post("/api/cv/score", json={}).status_code == 401


def test_default_scores_the_callers_own_profile(client, auth_headers, make_user):
    user = make_user()
    db.session.add(Skill(user_id=user.id, name="Python"))
    db.session.commit()

    resp = _score(client, auth_headers(user))

    assert resp.status_code == 200
    body = resp.get_json()
    assert 0 <= body["overall_score"] <= 100
    assert "Python" in body["skills"]
    assert body["job_match"] is None


def test_explicit_cv_text_and_job_description(client, auth_headers, make_user):
    resp = _score(
        client,
        auth_headers(make_user()),
        cv_text=(
            "SUMMARY\nPython engineer\n\nEXPERIENCE\n"
            "- Built APIs in Python and PostgreSQL.\n\n"
            "SKILLS\nPython, PostgreSQL"
        ),
        job_description="Required: Python, Kubernetes",
    )

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["job_match"]["required"] == ["Kubernetes", "Python"]
    assert body["job_match"]["matched"] == ["Python"]
    assert body["job_match"]["missing"] == ["Kubernetes"]


def test_oversized_input_is_rejected(client, auth_headers, make_user):
    from backend.api.profile.cv_score import MAX_CV_CHARS, MAX_JD_CHARS

    user = make_user()
    headers = auth_headers(user)
    assert _score(
        client, headers, cv_text="x" * (MAX_CV_CHARS + 1)
    ).status_code == 400
    assert _score(
        client, headers, job_description="x" * (MAX_JD_CHARS + 1)
    ).status_code == 400


def test_resume_text_flattens_the_structure(make_user):
    from backend.api.profile.resume import resume_data, resume_text

    user = make_user()
    db.session.add(Skill(user_id=user.id, name="Python"))
    db.session.commit()

    text = resume_text(resume_data(user))

    assert "Skills" in text
    assert "Python" in text


def test_pdf_upload_is_parsed_and_scored(client, auth_headers, make_user):
    pdf = _cv_pdf([
        "ADA AHMED", "ada@example.com",
        "SUMMARY", "Backend engineer with 6 years of Python.",
        "EXPERIENCE", "- Built APIs in Python and PostgreSQL, cutting latency 40%.",
        "EDUCATION", "BSc Computer Science",
        "SKILLS", "Python, PostgreSQL, Docker, AWS",
    ])

    resp = _upload(client, auth_headers(make_user()), pdf)

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["overall_score"] > 0
    assert body["extracted_chars"] > 0
    assert "Python" in body["skills"]


def test_pdf_upload_matches_a_job_description(client, auth_headers, make_user):
    pdf = _cv_pdf(["SKILLS", "Python, PostgreSQL"])

    resp = client.post(
        "/api/cv/analyze",
        data={
            "file": (io.BytesIO(pdf), "cv.pdf"),
            "job_description": "Required: Python, Kubernetes",
        },
        content_type="multipart/form-data",
        headers=auth_headers(make_user()),
    )

    assert resp.status_code == 200
    assert resp.get_json()["job_match"]["missing"] == ["Kubernetes"]


def test_non_pdf_bytes_are_rejected(client, auth_headers, make_user):
    resp = _upload(
        client, auth_headers(make_user()), b"MZ not a pdf", filename="cv.pdf"
    )

    assert resp.status_code == 400
    assert "PDF" in resp.get_json()["error"]


def test_disallowed_extension_is_rejected(client, auth_headers, make_user):
    resp = _upload(client, auth_headers(make_user()), b"%PDF-1.4", filename="cv.exe")

    assert resp.status_code == 400


def test_a_pdf_without_text_is_a_422(client, auth_headers, make_user):
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.rect(100, 100, 200, 200)  # graphics only, no text
    pdf.save()

    resp = _upload(client, auth_headers(make_user()), buffer.getvalue())

    assert resp.status_code == 422
    assert "scan" in resp.get_json()["error"].lower()
