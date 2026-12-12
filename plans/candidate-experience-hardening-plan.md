# Candidate Experience Hardening Plan

**Scope:** the core job-seeker features: Auth & Accounts · Candidate Profile & Public
Presence · Job Discovery & Matching · Applications & Tracking · AI Interviews &
Practice · CV Optimization (CVAI + Resume Builder).

**Design direction:** the redesign on `origin/feature/pr-review-branch` (build at
:3001) is the chosen product design. Every UX section below assumes that design
language (Peerlist-adapted, green brand, Geist/Instrument Serif, semantic tokens,
light + dark, `AppShell`, `stageshow`, reduced motion).

**How to read**

- **P0** = fix before the next production/beta exposure. **P1** = next milestone.
  **P2** = polish / future.
- **"$1M-grade"** means the code is worth paying for: correct and secure by
  construction, readable, tested at the seams that matter, observable in production,
  fast at real data volumes, and pleasant to change later. It does *not* mean more
  abstraction; it means fewer footguns and provable behavior.
- Grounded in the surveys of 2026-12-10. File references point at the current tree.

## Detailed feature plans

Each feature has its own self-contained plan (same priority system, expanded tasks,
acceptance criteria, test plan and milestones):

- [Auth & Accounts](candidate-auth-hardening.md)
- [Profile & Public Presence](candidate-profile-hardening.md)
- [Job Discovery & Matching](candidate-jobs-matching-hardening.md)
- [Applications & Tracking](candidate-applications-hardening.md)
- [AI Interviews & Practice](candidate-interviews-hardening.md)
- [CV Optimization (CVAI + Resume Builder)](candidate-cv-optimization-hardening.md)

The sections below are the condensed overview; the linked files are the working detail.

## Executive summary

| Feature | Biggest security move | Biggest quality move | Biggest UX move |
|---|---|---|---|
| Auth & Accounts | CSRF/Origin hardening + breached-password checks | Auth lifecycle state machine with abuse-case tests | Sessions/devices UI + MFA setup + OTP polish |
| Profile & Public Presence | Privacy serializer tests + image re-encode/strip | Aggregate profile API + schema-driven editor | Completeness meter, autosave, share sheet |
| Job Discovery & Matching | Escape ILIKE, allowlist filters, anti-scraping | FTS/trigram indexes + offline matching eval | Facets, match explanations, empty states |
| Applications & Tracking | Transition authz + private resume storage | Explicit state machine with audit + outbox | Candidate tracker timeline + reminders |
| AI Interviews & Practice | Recording access control + prompt-injection defenses | Provider resilience + rubric regression evals | Pre-flight check, resume, rubric report |
| CV Optimization | Safe PDF pipeline + sanitized AI output | Deterministic scoring engine + prompt evals | Score breakdown, diff-style rewrites, export |

---

## Cross-cutting foundations (do these first)

### Security
1. **Authorization regression suite (P0).** A pytest matrix that, for every endpoint
   touching a user resource, asserts: owner OK, other user 404/403, wrong org role 403,
   anonymous 401. The role matrix already exists in `backend/utils/org_permissions.py`;
   the tests are the missing half. Include an IDOR sweep of the 20+ profile section
   modules and the saved/applied job endpoints.
2. **Upload pipeline (P0).** Today uploads are local-disk files served by
   `app.py` from `/uploads/<path>`. Move to: private storage, random opaque names,
   signed/short-lived serving, image re-encode (strip EXIF/GPS), PDF allowlist,
   per-type size caps, malware scan hook. Reuse `backend/utils/security.py` checks.
3. **Secrets & supply chain (P0/P1).** Keep `pip-audit` in CI; add `gitleaks` to
   pre-commit/CI; rotate any key that ever touched the repo; fix
   `backend/.env.vps.example` leaking a real-looking RDS host; add Dependabot for
   `admin/`, Actions and Docker images.
4. **Privacy findings (P0).** From `docs/SECURITY_PERFORMANCE_REVIEW.md`: FR-01 public
   recordings, FR-02/03/04 privacy leaks, FR-05 URL schemes, FR-08 analytics IPs. These
   are already documented with fixes; schedule them into feature work below.
5. **Abuse controls (P1).** Rate limits exist per endpoint; add per-scenario caps
   (OTP, apply, AI), and regression tests so a renamed endpoint cannot silently lose
   its limit (`backend/tests/test_rate_limits.py` is the guard).

### $1M-grade code
1. **Frontend API layer (P0).** Replace ad-hoc `fetch` (~268 call sites across 69 files)
   with a small typed client on top of the existing `utils/auth.js` wrapper: one place
   for base URL, credentials, error normalization, abort signals and contract shapes.
   This is the foundation every feature plan below builds on.
2. **Error boundary + observability (P0).** Add a React error boundary around routes;
   enable Sentry in production (`SENTRY_DSN` is already supported); ensure request IDs
   surface in client errors.
3. **Coverage gates (P1).** `pytest-cov` is installed but unused; set incremental
   coverage targets (e.g. new modules ≥ 80%) rather than a global number.
4. **Accessibility baseline (P1).** WCAG 2.2 AA: axe checks in Playwright, keyboard
   traversal tests for the shell, focus management for modals.
5. **Design system adoption (P1).** Follow the 3001 redesign: `components/ui`,
   `components/motion`, `ThemeContext`, `AppShell`/`OrgAppShell`, `stageshow` for
   marketing surfaces. Do not fork a third visual language.

### UX
- Adopt the 3001 shell (left rail, focused center column, right rail, mobile bottom
  nav), dark mode and reduced motion everywhere.
- Standardize the four states for every screen: loading (`SmartSkeleton`), empty
  (`EmptyState`), error (retry + human message), success (toast, sonner).
- Onboarding: a single checklist that spans the six features (verify email → complete
  profile → set job preferences → first application → first practice interview →
  first CV analysis).

---

## 1. Auth & Accounts

### Current state (facts)
- Access JWT 15 min in memory (`frontend/src/utils/auth.js`); opaque refresh token in
  HttpOnly cookie with rotation, reuse detection and family revocation
  (`backend/api/auth/session.py`).
- Email OTP verification (HMAC-hashed codes, 10 min TTL, 5 attempts, resend cooldown),
  login lockout (5 attempts / 15 min), bcrypt, `token_version` revocation,
  endpoint-level rate limits, password policy config.
- No MFA, no session/device list, no breached-password check. Password reset and email
  change flows exist.

### Security plan
| # | Item | Priority |
|---|---|---|
| A1 | CSRF/Origin hardening on refresh & cookie flows: verify `Origin`/`Referer`, keep `SameSite=None` only with a double-submit token or custom header; test cookie flags per environment | P0 |
| A2 | Breached-password screening (HIBP k-anonymity) at register/reset; keep the existing policy checks | P0 |
| A3 | Abuse-case tests: refresh replay → family revoked, lockout expiry, OTP brute force, cross-user token use, cookie flags in prod vs dev | P0 |
| A4 | Account-enumeration audit across register/forgot/resend OTP (uniform messages & timing) | P1 |
| A5 | MFA (TOTP first, passkeys later) with step-up on password/email change, session revoke, org admin actions | P1 |
| A6 | Session/device management UI backed by refresh-token families (UA/IP are already stored) | P1 |
| A7 | Suspicious-login email + security-event alerting (failed logins, lockouts, refresh reuse) | P2 |
| A8 | Email deliverability: SPF/DKIM/DMARC (open items in `docs/EMAIL_DNS.md`); never log OTPs in production (`ALLOW_DEV_OTP_LOG`) | P1 |

### $1M-grade code plan
- Model the token lifecycle (issue → refresh → rotate → reuse-detect → revoke) as a
  small explicit state machine; property-based tests for invariants (one live token per
  family, replay always revokes).
- Make `utils/auth.js` the single source of truth; treat localStorage auth flags as
  first-paint hints only (never a decision input).
- Add the global API error map + error boundary (foundations) so auth failures render
  consistently instead of per-page `console.error`.
- Observability: counters for login success/fail, lockouts, refresh reuse, OTP sends.

### UX plan (3001 design)
- Auth screens on the new `AuthLayout`: inline requirement checklist, strength meter,
  show/hide, correct `autocomplete` attributes, disabled-while-submitting with spinner.
- OTP: 6-box input, paste support, autofocus, visible resend countdown, success state.
- Lockout: countdown + "reset password" path instead of a dead end.
- Settings: sessions list with device/date/revoke, MFA setup wizard with recovery codes.
- Dark mode, reduced motion, labelled errors with an error summary on submit.

### Milestones
M1: A1–A3. M2: A5–A6 + UX screens. M3: A4, A7, A8.

---

## 2. Candidate Profile & Public Presence

### Current state (facts)
- 20+ section editors under `frontend/src/pages/individual/components/sections/` mapping
  to many backend CRUD modules in `backend/api/profile/`.
- Public identity: profile slug, shareable profiles, public pages at `/:slug` and
  `/in/:slug` (`to_public_dict` serializers), profile analytics, avatar/banner uploads,
  timezone preference, skill taxonomy and assessments.

### Security plan
| # | Item | Priority |
|---|---|---|
| P1 | Privacy serializer matrix tests: `to_public_dict`/`to_search_dict` never expose email, phone, address, internal ids/flags, private sections | P0 |
| P2 | Image pipeline: re-encode avatars/banners, strip EXIF/GPS, opaque filenames, size caps; reject SVG or sanitize it | P0 |
| P3 | IDOR + mass-assignment tests per section endpoint (ownership scoping, field allowlists, pagination caps) | P0 |
| P4 | Analytics privacy: hash/truncate IPs, retention window, aggregate-only exports (FR-08) | P1 |
| P5 | Public-profile scraping controls: rate limits, robots, optional "hide from search engines" | P1 |
| P6 | Slug lifecycle: reserve, redirect history, prevent impersonation, cooldown after change | P2 |

### $1M-grade code plan
- Replace the 20 bespoke editors with one schema-driven editor (field schema shared by
  client and server validation) so a new section is data, not 3 files.
- Add an aggregate `GET /api/profile/me` (single round-trip, ETag) and `If-Match`
  optimistic concurrency on writes; today the page waterfalls many calls.
- Image service on the backend (Pillow): variants (thumb/medium/full), lazy loading,
  cache headers.
- Tests: serializer privacy matrix, section CRUD contract tests, editor component tests.

### UX plan (3001 design)
- Profile completeness meter + guided checklist deep-linking to each section.
- Autosave with debounce, dirty-state guard on navigation, and per-section status.
- Drag-and-drop section ordering; inline preview; "view as visitor" toggle.
- Share sheet: copy link, QR, per-shareable-profile analytics link.
- Public profile rendered in the 3001 typography; owner sees edit affordances, visitors don't.
- Form a11y: fieldset/legend, `aria-describedby` errors, error summary, mobile-first layout.

### Milestones
M1: P1–P3. M2: aggregate API + schema-driven editor. M3: UX completeness/share/a11y, P4–P5.

---

## 3. Job Discovery & Matching

### Current state (facts)
- Candidate job pages `/in/jobs`, `/in/jobs/:slug`, alerts, saved jobs (`backend/api/ind`).
- Matching subsystem in `backend/recommendations/` with pgvector embedding tables
  (`recommendation_profile_embeddings`, `recommendation_job_embeddings`), search and
  explain endpoints; universal search `backend/api/search`; company follows;
  `frontend/src/utils/searchRanking.js` and `jobMeta.js` on the client.

### Security plan
| # | Item | Priority |
|---|---|---|
| J1 | Escape `%`/`_` in ILIKE search inputs (open INFO item in `SECURITY_TODO.md`) | P0 |
| J2 | Allowlist sort/filter params, cap page size, validate ids | P0 |
| J3 | Anti-scraping: rate limits + bot heuristics on job/search list endpoints; monitor burst patterns | P1 |
| J4 | Saved/applied IDOR tests; recommendation "explain" must not reveal other users' profile data | P0 |
| J5 | Embedding lifecycle: delete/refresh on profile change and account deletion | P1 |

### $1M-grade code plan
- Search: Postgres full-text + `pg_trgm` indexes (FR-06), cursor pagination, query-plan
  regression tests, Redis caching for hot queries; move ranking server-side where it
  belongs (keep `searchRanking.js` only for instant client filtering).
- Matching: an offline evaluation harness (labeled job/profile pairs, nDCG/MRR) so
  changes to embeddings/prompts are measured, not vibes; embedding refresh pipeline
  triggered by profile/job updates; dedupe + diversity in feeds; log exposure for the
  feedback loop.
- Frontend: streamed/virtualized lists, `SmartSkeleton`, abortable debounced search
  (the `GlobalSearch` pattern), retry on error.

### UX plan (3001 design)
- Faceted filters: Gulf/Pakistan country chips (already in the product), salary,
  remote, seniority, company; filter state in the URL.
- Match score with a "why this job" explanation (skills overlap, location, salary fit).
- One-tap save/apply from cards; job alerts management (create/edit/pause).
- Empty and no-results states with guidance; relevance feedback (thumbs); keyboard-first
  search; mobile bottom-nav integration.

### Milestones
M1: J1–J4. M2: search indexes + eval harness. M3: facets, explanations, alerts UX.

---

## 4. Applications & Tracking

### Current state (facts)
- `applications` model, saved/applied job endpoints, org pipeline pages, interview
  scheduling, notifications through the outbox (email/Kafka/Socket.IO).

### Security plan
| # | Item | Priority |
|---|---|---|
| AP1 | Transition authorization: candidate may only withdraw own application; org changes require the pipeline permission from the role matrix; every transition audited | P0 |
| AP2 | Resume/attachment storage through the private upload pipeline (no static `/uploads` exposure); signed access only | P0 |
| AP3 | Duplicate-application prevention (unique constraint or idempotency key) + rate limits on apply/withdraw | P1 |
| AP4 | Notification payloads never include internal notes or PII beyond what the recipient owns | P1 |

### $1M-grade code plan
- Explicit application state machine (applied → screening → interview → offer → hired /
  rejected / withdrawn) with allowed-transition table, transactional updates and outbox
  events on each transition; history table like `interview_decision_history`.
- Idempotent consumers; counts from aggregates, not client math.
- Tests: full transition matrix (allowed + forbidden), concurrency (double apply),
  outbox event emitted exactly once.

### UX plan (3001 design)
- Candidate tracker: timeline/kanban per application with status history, next steps,
  reminders and interview links.
- Withdraw with confirmation + reason; re-apply guidance.
- Org side: pipeline drag-and-drop with optimistic update and undo, clear permission
  states.
- Empty states for "no applications yet" with job suggestions.

### Milestones
M1: AP1–AP2. M2: state machine + tests. M3: tracker UX + pipeline polish.

---

## 5. AI Interviews & Practice

### Current state (facts)
- `InterviewRoom` (text/voice/video), `TextInterview`, `VideoRoom` (LiveKit),
  `ThinkingDisplay`, analysis pages, practice dashboard/room, AI agents, CVAI mock
  interviews, conversation memory/messages, token usage and budget (`AIBudgetError` →
  402), provider manager (Groq default, OpenAI, OpenRouter), Egress recording.

### Security plan
| # | Item | Priority |
|---|---|---|
| I1 | Recording access control (FR-01, HIGH): signed URLs, authz per owner/org, retention policy, no public buckets | P0 |
| I2 | Prompt-injection defense: delimit untrusted candidate/CV text, system prompts server-side only, sanitize model output, no tools reachable from candidate text | P0 |
| I3 | LiveKit: least-privilege short-TTL tokens, webhook signature verification, private recording storage | P1 |
| I4 | Budget abuse: per-user allowance (exists), endpoint limits, provider kill switch, keys never shipped to the client | P1 |
| I5 | Consent & retention: recording notice, transcript retention window, deletion integrated with account deletion | P1 |

### $1M-grade code plan
- Reliability: provider fallback chain, explicit timeouts, streaming with backpressure,
  idempotent message persistence, outbox for analysis jobs, reconnect-safe Socket.IO.
- Evaluation: golden transcripts, rubric-scoring regression tests, bias/fairness review,
  human-in-the-loop for adverse decisions, explainable reports (EU AI Act-style
  transparency), versioned prompts.
- Cost: per-interview token accounting dashboard, caching, hard budget caps.
- Tests: mocked providers, budget exhaustion, socket reconnect, video token authz.

### UX plan (3001 design)
- Pre-flight check (mic/cam/network), consent screen, countdown, reconnect/resume states.
- Captions and transcript view; talk-vs-type toggle; autosaving answers.
- Clear AI "thinking" states (the redesign's `ThinkingDisplay`), then a structured
  feedback report: rubric scores, strengths, gaps, next practice steps.
- Practice mode with hints and difficulty; reduced motion; mobile support; graceful
  degradation when video is disabled (`REACT_APP_VIDEO_ENABLED`).

### Milestones
M1: I1–I2. M2: evaluations + reliability. M3: UX report & practice flow.

---

## 6. CV Optimization (CVAI + Resume Builder)

### Current state (facts)
- CVAI coaching pages (`/in/coaching/*`: skills, quizzes, projects, plan, interviews,
  authoring) backed by `backend/api/mentorship`, `mock_interviews`, `projects`, `quizzes`;
  resume builder `/in/resume/builder`; skill taxonomy/gap and assessments;
  profile embeddings for recommendations.

### Security plan
| # | Item | Priority |
|---|---|---|
| C1 | CV/PDF uploads: safe parsing, type/size caps, private storage, signed access, no shell, malware scan | P0 |
| C2 | Treat AI output as untrusted: sanitize markdown (no raw HTML pass-through), no `dangerouslySetInnerHTML` | P0 |
| C3 | Prompt injection via CV text: delimit, ignore embedded instructions; PII minimization/redaction before providers; retention & DPA | P1 |
| C4 | Authoring permissions: reviewer/admin gates enforced server-side; seed scripts never run in production | P1 |

### $1M-grade code plan
- Deterministic ATS-style scoring engine with unit tests (section parsing, keyword
  extraction, normalization, weighting) so the score is explainable and stable.
- Versioned prompts + a small labeled eval set of CVs with regression metrics for
  rewrite quality; latency and cost budgets per analysis; cache by content hash.
- Resume builder: one structured source of truth, server-side PDF export, template
  registry, snapshot/version history.
- Tests: parsers, scoring, prompt evals, privacy of generated artifacts.

### UX plan (3001 design)
- Upload → analysis report: overall score, per-section breakdown, missing keywords,
  rewrite suggestions in a diff view with one-click apply to the profile.
- Progress states during analysis; before/after comparison; export and share.
- Link results into the coaching path (skills → quizzes → projects) and mock interviews.
- Empty/error states, accessible upload (drag-drop + file input), dark mode.

### Milestones
M1: C1–C2. M2: scoring engine + eval set. M3: report UX + resume builder export.

---

## Sequencing roadmap

| Phase | Contents | Exit criteria |
|---|---|---|
| 0. Foundations | API client, error boundary, upload pipeline, authz test matrix, 3001 shell adoption | High-severity findings closed; shell live on new design |
| 1. Identity | Auth & Profile P0s, sessions/MFA | Abuse-case tests green; privacy matrix green |
| 2. Opportunity | Jobs/Applications P0s, search indexes, state machine | Matching eval baseline; pipeline authz matrix green |
| 3. Intelligence | Interviews/CV P0s, evals, rubric reports | Prompt-injection and recording tests green |
| 4. Polish | P1/P2 UX across all six, accessibility audit | axe clean; task-success study on 5 flows |

## Success metrics

- **Security**: zero open HIGH findings; every user-resource endpoint covered by the
  authz matrix; uploads never publicly enumerable.
- **Quality**: p95 API latency budget per feature; error rate < 0.5%; new-module
  coverage ≥ 80%; every migration single-head.
- **UX**: WCAG 2.2 AA audit passes; task success > 90% on the six core flows;
  time-to-first-application < 10 minutes for a new user.

## Open questions

1. Is billing coming back soon, or stays free beta? (Affects paywall/upsell UX.)
2. Should MFA be mandatory for org admins, optional for candidates?
3. Video interviews on the 2 GB production box: keep the `video` profile optional?
4. Keep the "CVAI" internal name or rename the candidate coaching area?
5. How far do we adopt the 3001 branch before merging it into `underdev`?
