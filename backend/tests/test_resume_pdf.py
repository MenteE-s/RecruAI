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


def test_snapshots_round_trip_and_reexport(client, auth_headers, make_user):
    user = make_user()
    headers = auth_headers(user)

    created = client.post(
        "/api/resume/snapshots",
        json={"label": "Before rewrite", "template": "classic"},
        headers=headers,
    )
    assert created.status_code == 201
    snapshot_id = created.get_json()["id"]
    assert created.get_json()["label"] == "Before rewrite"

    listed = client.get("/api/resume/snapshots", headers=headers)
    assert listed.status_code == 200
    assert [row["id"] for row in listed.get_json()] == [snapshot_id]

    full = client.get(f"/api/resume/snapshots/{snapshot_id}", headers=headers)
    assert full.status_code == 200
    assert "sections" in full.get_json()["content"]

    pdf = client.post(
        f"/api/resume/snapshots/{snapshot_id}/export", headers=headers
    )
    assert pdf.status_code == 200
    assert pdf.data.startswith(b"%PDF")

    deleted = client.delete(
        f"/api/resume/snapshots/{snapshot_id}", headers=headers
    )
    assert deleted.status_code == 200
    assert client.get(
        f"/api/resume/snapshots/{snapshot_id}", headers=headers
    ).status_code == 404


def test_other_users_snapshots_are_invisible(client, auth_headers, make_user):
    owner = make_user(email="owner@example.com")
    other = make_user(email="other@example.com")
    created = client.post(
        "/api/resume/snapshots", json={}, headers=auth_headers(owner)
    )
    snapshot_id = created.get_json()["id"]
    headers = auth_headers(other)

    assert client.get(
        f"/api/resume/snapshots/{snapshot_id}", headers=headers
    ).status_code == 404
    assert client.post(
        f"/api/resume/snapshots/{snapshot_id}/export", headers=headers
    ).status_code == 404
    assert client.delete(
        f"/api/resume/snapshots/{snapshot_id}", headers=headers
    ).status_code == 404
    assert client.get("/api/resume/snapshots", headers=headers).get_json() == []


def test_snapshot_history_is_capped(client, auth_headers, make_user):
    from backend.api.profile.resume import MAX_SNAPSHOTS_PER_USER
    from backend.models import ResumeSnapshot

    user = make_user()
    headers = auth_headers(user)
    for index in range(MAX_SNAPSHOTS_PER_USER + 2):
        resp = client.post(
            "/api/resume/snapshots", json={"label": f"v{index}"}, headers=headers
        )
        assert resp.status_code == 201

    assert ResumeSnapshot.query.filter_by(user_id=user.id).count() == MAX_SNAPSHOTS_PER_USER
    listed = client.get("/api/resume/snapshots", headers=headers).get_json()
    # Newest first, oldest pruned.
    assert listed[0]["label"] == f"v{MAX_SNAPSHOTS_PER_USER + 1}"
