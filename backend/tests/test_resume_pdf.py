"""Resume builder: structured preview and server-side PDF export."""

from backend.extensions import db
from backend.models import Skill
from backend.utils.resume_pdf import build_resume_pdf


def _export(client, headers, template=None):
    body = {"template": template} if template else {}
    return client.post("/api/resume/export", json=body, headers=headers)


def test_export_returns_a_pdf_for_the_signed_in_user(client, auth_headers, make_user):
    user = make_user()
    db.session.add(Skill(user_id=user.id, name="Python"))
    db.session.commit()

    resp = _export(client, auth_headers(user))

    assert resp.status_code == 200
    assert resp.mimetype == "application/pdf"
    assert "attachment" in resp.headers["Content-Disposition"]
    assert resp.data.startswith(b"%PDF")
    assert len(resp.data) > 500


def test_export_requires_auth(client):
    assert client.post("/api/resume/export", json={}).status_code == 401


def test_unknown_template_is_rejected(client, auth_headers, make_user):
    resp = _export(client, auth_headers(make_user()), template="hologram")

    assert resp.status_code == 400
    assert "modern" in resp.get_json()["error"]


def test_preview_is_the_structured_source_of_truth(client, auth_headers, make_user):
    user = make_user()
    db.session.add(Skill(user_id=user.id, name="Python"))
    db.session.commit()

    resp = client.get("/api/resume/preview", headers=auth_headers(user))

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["name"] == user.name
    titles = [section["title"] for section in body["sections"]]
    assert "Skills" in titles
    skills = next(s for s in body["sections"] if s["title"] == "Skills")
    assert "Python" in skills["entries"][0]["detail"]


def test_markup_and_non_latin_text_are_rendered_as_text():
    pdf = build_resume_pdf({
        "name": "<b>Bold</b> & 名字",
        "headline": "Engineer <script>alert(1)</script>",
        "contact": ["me@example.com"],
        "sections": [{
            "title": "Summary",
            "entries": [{"detail": "a < b & c", "bullets": ["<i>x</i>"]}],
        }],
    })

    assert pdf.startswith(b"%PDF")


def test_empty_resume_still_renders():
    assert build_resume_pdf({}).startswith(b"%PDF")
