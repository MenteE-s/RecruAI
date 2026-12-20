"""CV score endpoint: the deterministic report over the caller's profile."""

from backend.extensions import db
from backend.models import Skill


def _score(client, headers, **body):
    return client.post("/api/cv/score", json=body, headers=headers)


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
