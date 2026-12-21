"""Deterministic, explainable CV scoring (ATS-style).

The score comes from code, not from a model: the same CV always produces the
same report, every point is attributable to a named component, and no network
call is involved. That is what makes the number defensible to a candidate
("your experience section has no quantified outcomes") instead of opaque.

Three pure stages:

* ``parse_sections`` recognises the usual CV headings, tolerating the many
  spellings people actually use ("Work History", "TECHNICAL SKILLS:").
* ``extract_skills`` maps free text onto the shared skill taxonomy, so a CV
  and a job description are compared in one vocabulary.
* ``score_cv`` weights five components and returns the breakdown that
  produced the total.

A model may still write the coaching prose later; it must never own the score.
"""

import re

from .skill_taxonomy import SKILLS

# Heading spellings -> canonical section. Add an alias here, not a new branch.
SECTION_ALIASES = {
    "summary": (
        "summary", "professional summary", "profile", "about",
        "objective", "career objective",
    ),
    "experience": (
        "experience", "work experience", "professional experience",
        "employment history", "work history", "employment",
    ),
    "education": ("education", "academic background", "academics"),
    "skills": (
        "skills", "technical skills", "core competencies", "technologies",
        "tech stack", "competencies",
    ),
    "projects": ("projects", "personal projects", "selected projects"),
    "certifications": ("certifications", "certificates", "licenses"),
    "awards": ("awards", "honors", "honours", "achievements"),
    "publications": ("publications", "papers"),
    "languages": ("languages",),
}

_ALIAS_TO_SECTION = {
    alias: section for section, aliases in SECTION_ALIASES.items() for alias in aliases
}

# What a hiring screen expects to find. Extras are reported, not required.
CORE_SECTIONS = ("summary", "experience", "education", "skills")

# Component weights, summing to 100. Kept explicit so a report and the total
# can never disagree.
WEIGHTS = {
    "sections": 30,
    "skills": 30,
    "experience_evidence": 20,
    "contact": 10,
    "readability": 10,
}

MAX_HEADING_CHARS = 60

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(
    r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"
)
_LINK_RE = re.compile(r"(https?://\S+|(?:www\.|linkedin\.com/|github\.com/)\S+)", re.I)
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_METRIC_RE = re.compile(
    r"(\d+(?:\.\d+)?\s?%|\$\s?\d[\d,]*|\b\d{2,}\b|\b\d+\s?(?:years?|months?|weeks?)\b)",
    re.I,
)
_ACTION_VERBS = frozenset({
    "built", "led", "designed", "implemented", "improved", "reduced",
    "increased", "shipped", "migrated", "automated", "owned", "launched",
    "optimized", "optimised", "mentored", "delivered", "scaled", "created",
    "developed", "architected",
})


def normalize_heading(line):
    """Lowercase a suspected heading and strip decoration ("• SKILLS: ")."""
    key = (line or "").strip().lower()
    key = key.strip(" \t:•·-–—_|")
    return re.sub(r"\s+", " ", key)


def parse_sections(text):
    """Split CV text into canonical sections.

    Returns ``{"header": str, <section>: str, ...}``. Text before the first
    recognised heading is the header block (name, contact details). A repeated
    heading appends to the same section rather than overwriting it.
    """
    sections = {"header": []}
    current = "header"
    for line in (text or "").splitlines():
        stripped = line.strip()
        if stripped and len(stripped) <= MAX_HEADING_CHARS:
            section = _ALIAS_TO_SECTION.get(normalize_heading(stripped))
            if section:
                current = section
                sections.setdefault(current, [])
                continue
        sections.setdefault(current, []).append(line)
    return {name: "\n".join(lines).strip() for name, lines in sections.items()}


_SKILL_PHRASES = None

# A skill phrase is matched as a whole token sequence, not a substring: "js"
# must not match inside "react.js" and "c" must not match inside "css".
_TOKEN_RE = re.compile(r"[a-z0-9+#]+")
_CASED_TOKEN_RE = re.compile(r"[A-Za-z0-9+#]+")


def _skill_phrases():
    """(token tuple, slug) for every taxonomy name, slug and alias."""
    global _SKILL_PHRASES
    if _SKILL_PHRASES is None:
        phrases = set()
        for entry in SKILLS.values():
            candidates = {entry["name"], entry["slug"].replace("-", " ")}
            candidates.update(entry["aliases"])
            for candidate in candidates:
                tokens = tuple(_TOKEN_RE.findall(candidate.lower()))
                if tokens:
                    phrases.add((tokens, entry["slug"]))
        _SKILL_PHRASES = sorted(phrases)
    return _SKILL_PHRASES


def extract_skills(text):
    """Canonical skill names found in free text, sorted and de-duplicated.

    Matching is lexical and deterministic. One- and two-character skills
    ("Go", "C", "CV") are only trusted when written capitalized, because in
    prose they are ordinary words; "CV" as the document itself remains an
    accepted ambiguity.
    """
    lowered = (text or "").lower()
    tokens = _TOKEN_RE.findall(lowered)
    if not tokens:
        return []
    cased = _CASED_TOKEN_RE.findall(text or "")

    found = set()
    for phrase, slug in _skill_phrases():
        size = len(phrase)
        for start in range(len(tokens) - size + 1):
            if tuple(tokens[start:start + size]) != phrase:
                continue
            if (
                size == 1
                and len(phrase[0]) <= 2
                and start < len(cased)
                and cased[start] == cased[start].lower()
            ):
                continue
            found.add(slug)
            break
    return sorted((SKILLS[slug]["name"] for slug in found), key=str.lower)


def _fraction(earned, possible):
    if not possible:
        return 0.0
    return max(0.0, min(1.0, earned / possible))


def _score_sections(sections):
    present = [name for name in CORE_SECTIONS if sections.get(name)]
    missing = [name for name in CORE_SECTIONS if not sections.get(name)]
    reasons = [f"found: {', '.join(present)}"] if present else []
    if missing:
        reasons.append(f"missing: {', '.join(missing)}")
    return _fraction(len(present), len(CORE_SECTIONS)), reasons


def _score_skills(cv_skills, job_description):
    job_skills = extract_skills(job_description) if job_description else []
    if job_skills:
        matched = sorted(set(job_skills) & set(cv_skills), key=str.lower)
        ratio = _fraction(len(matched), len(job_skills))
        missing = sorted(set(job_skills) - set(cv_skills), key=str.lower)
        reasons = [
            f"{len(matched)}/{len(job_skills)} required skills present",
        ]
        if missing:
            reasons.append(f"missing: {', '.join(missing)}")
        return ratio, reasons, {
            "required": job_skills,
            "matched": matched,
            "missing": missing,
        }
    # No job description: reward breadth, capped where more adds no signal.
    breadth = _fraction(len(cv_skills), 10)
    return (
        breadth,
        [f"{len(cv_skills)} recognised skills (10 = full credit)"],
        None,
    )


def _score_experience_evidence(sections):
    text = sections.get("experience") or ""
    if not text:
        return 0.0, ["no experience section to assess"]

    metrics = _METRIC_RE.findall(text)
    verbs = {
        word for word in re.findall(r"[a-z]+", text.lower())
        if word in _ACTION_VERBS
    }
    has_years = bool(_YEAR_RE.search(text))

    earned = min(len(metrics), 3) + (1 if verbs else 0) + (1 if has_years else 0)
    possible = 5
    reasons = [
        f"{min(len(metrics), 3)}/3 quantified results",
        "action verbs" if verbs else "no strong action verbs",
        "date range present" if has_years else "no dates in experience",
    ]
    return _fraction(earned, possible), reasons


def _score_contact(header):
    checks = {
        "email": bool(_EMAIL_RE.search(header)),
        "phone": bool(_PHONE_RE.search(header)),
        "link": bool(_LINK_RE.search(header)),
    }
    reasons = [name for name, ok in checks.items() if ok]
    missing = [name for name, ok in checks.items() if not ok]
    if missing:
        reasons.append(f"missing: {', '.join(missing)}")
    return _fraction(sum(checks.values()), len(checks)), reasons


def _score_readability(text):
    words = len((text or "").split())
    if words == 0:
        return 0.0, ["empty document"]

    # A CV is a summary: too short has no evidence, too long stops being read.
    if words < 200:
        length = words / 200
    elif words <= 900:
        length = 1.0
    else:
        length = max(0.5, 900 / words)

    bullets = sum(
        1 for line in (text or "").splitlines()
        if line.strip().startswith(("-", "•", "*", "·"))
    )
    layout = _fraction(bullets, 5)
    reasons = [
        f"{words} words",
        f"{bullets} bullet points",
    ]
    return round(0.7 * length + 0.3 * layout, 3), reasons


def score_cv(cv_text, job_description=None):
    """Score one CV, optionally against a job description.

    Returns an explainable report::

        {"overall_score": 68.0,
         "components": {"skills": {"score": 0.5, "max": 30, "points": 15.0,
                                   "reasons": [...]}, ...},
         "sections_found": [...], "sections_missing": [...],
         "skills": [...], "job_match": {...} or None}

    Deterministic: identical inputs produce an identical report, and every
    list is sorted.
    """
    text = cv_text or ""
    sections = parse_sections(text)
    cv_skills = extract_skills(text)

    section_ratio, section_reasons = _score_sections(sections)
    skill_ratio, skill_reasons, job_match = _score_skills(
        cv_skills, job_description
    )
    evidence_ratio, evidence_reasons = _score_experience_evidence(sections)
    contact_ratio, contact_reasons = _score_contact(sections.get("header", ""))
    readability_ratio, readability_reasons = _score_readability(text)

    ratios = {
        "sections": (section_ratio, section_reasons),
        "skills": (skill_ratio, skill_reasons),
        "experience_evidence": (evidence_ratio, evidence_reasons),
        "contact": (contact_ratio, contact_reasons),
        "readability": (readability_ratio, readability_reasons),
    }

    components = {}
    total = 0.0
    for name, weight in WEIGHTS.items():
        ratio, reasons = ratios[name]
        points = round(weight * ratio, 1)
        total += points
        components[name] = {
            "score": round(ratio, 3),
            "max": weight,
            "points": points,
            "reasons": reasons,
        }

    return {
        "overall_score": round(total, 1),
        "components": components,
        "sections_found": sorted(name for name, body in sections.items() if body and name != "header"),
        "sections_missing": [name for name in CORE_SECTIONS if not sections.get(name)],
        "skills": cv_skills,
        "job_match": job_match,
    }
