# Candidate CV Optimization Hardening Plan

> Part of the candidate experience hardening set. Overview and cross-cutting
> foundations: `candidate-experience-hardening-plan.md`. Design direction: the 3001
> redesign (`origin/feature/pr-review-branch`).

**Scope:** CV upload and analysis, ATS-style scoring, AI rewrite suggestions, resume
builder, CVAI coaching (skills, quizzes, projects, mentorship plans), skill gap.
**Priority:** P0 = before next production/beta exposure · P1 = next milestone · P2 = later.

## 1. Current state (verified)

- CVAI coaching area `/in/coaching/*` (skills, quizzes, projects, plan, interviews,
  authoring) backed by `backend/api/mentorship`, `mock_interviews`, `projects`,
  `quizzes`; resume builder `/in/resume/builder`; skill taxonomy/gap and assessments
  (`backend/utils/skill_*`, `backend/api/profile/assessments.py`); profile embeddings
  feed recommendations.
- AI access via provider manager with budget; uploads handled by the generic local-disk
  pipeline; markdown rendered with `react-markdown` + `remark-gfm`.

## 2. Security plan

**Threat model:** malicious PDFs, stored XSS via AI output, prompt injection embedded
in CVs, PII sent to external providers without minimization, unauthenticated authoring
actions, seed scripts reaching production.

| ID | Task | Priority | Acceptance criteria |
|---|---|---|---|
| C1 | CV/PDF uploads: safe parsing, type/size caps, private storage, signed access, no shell, malware scan hook | P0 | Invalid/oversized files rejected; URL without signature denied |
| C2 | Treat AI output as untrusted: sanitize markdown, no raw HTML pass-through, no `dangerouslySetInnerHTML` | P0 | XSS payload in model output renders as text |
| C3 | Prompt injection via CV text: delimit, ignore embedded instructions; PII minimization/redaction before providers; retention & DPA | P1 | Adversarial CV cannot change scoring behavior; provider payload contains only allowed fields |
| C4 | Authoring permissions server-side; seed scripts refuse to run in production | P1 | Reviewer-only endpoints 403 for normal users; seeds no-op with `PRODUCTION=1` |

## 3. $1M-grade code plan

- **Deterministic scoring engine (P0):** section parsing, keyword extraction,
  normalization and weighting with unit tests, so the ATS-style score is explainable
  and stable across runs.
- **Prompt evaluation set (P0):** a small labeled CV corpus with regression metrics for
  rewrite quality; versioned prompts; latency and cost budgets per analysis; cache by
  content hash.
- **Resume builder (P1):** one structured source of truth, server-side PDF export,
  template registry, version history/snapshots.
- **Tests (P1):** parsers, scoring, prompt evals, generated-artifact privacy.

## 4. UX plan (3001 design)

- **Upload → report:** overall score, per-section breakdown, missing keywords, rewrite
  suggestions in a diff view with one-click apply to profile sections.
- **Progress states** during analysis (staged: parsing → scoring → suggestions);
  before/after comparison; export and share.
- **Coaching link:** results feed the CVAI path (skills → quizzes → projects) and mock
  interviews.
- **Accessibility:** drag-drop plus file input, clear errors, keyboard support, dark
  mode.

## 5. Test plan

- Backend: PDF pipeline, scoring engine unit tests, prompt-injection corpus, authoring
  permission matrix, cache correctness.
- Frontend: upload states, diff view, apply-to-profile, export.

## 6. Milestones

| Milestone | Contents | Exit criteria |
|---|---|---|
| M1 | C1–C2 | Upload and sanitization tests green |
| M2 | Scoring engine + eval set | Baseline metrics recorded; score reproducible |
| M3 | Report UX + resume builder export | Usability test on "improve my CV" passes |
