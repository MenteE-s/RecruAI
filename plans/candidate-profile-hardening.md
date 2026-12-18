# Candidate Profile & Public Presence Hardening Plan

> Part of the candidate experience hardening set. Overview and cross-cutting
> foundations: `candidate-experience-hardening-plan.md`. Design direction: the 3001
> redesign (`origin/feature/pr-review-branch`).

**Scope:** profile sections, avatar/banner uploads, shareable profiles, public profile
pages (`/:slug`, `/in/:slug`), profile analytics, privacy controls, slugs.
**Priority:** P0 = before next production/beta exposure · P1 = next milestone · P2 = later.

## 1. Current state (verified)

- 20+ section editors under `frontend/src/pages/individual/components/sections/`
  backed by many CRUD modules in `backend/api/profile/`.
- Public serializers `to_public_dict()` / `to_search_dict()` on models
  (`backend/models/user.py`, `organization.py`); public pages at `/:slug` and
  `/in/:slug`; shareable profiles; profile analytics; `is_discoverable` privacy flag.
- Uploads are local-disk files served by the app from `/uploads/<path>`
  (`backend/app.py`); extension allowlist, size cap and path-traversal checks exist in
  `backend/utils/security.py`.
- Timezone preference in localStorage + `backend/api/users` timezone endpoints.

## 2. Security plan

**Threat model:** IDOR on section endpoints, mass assignment, PII leakage through
public/search serializers, malicious image uploads (EXIF GPS, SVG scripts, path
traversal), analytics IP retention, profile scraping, slug impersonation.

| ID | Task | Priority | Acceptance criteria |
|---|---|---|---|
| P1 | Privacy serializer matrix tests: every `to_public_dict`/`to_search_dict` output asserted to exclude email, phone, address, internal ids/flags, private sections | P0 | A fixture user with all fields set produces no private field on any public endpoint |
| P2 | Image pipeline: re-encode avatars/banners, strip EXIF/GPS, opaque filenames, size caps, reject or sanitize SVG | P0 | Uploaded JPEG with GPS metadata has none after processing; SVG rejected or sanitized |
| P3 | IDOR + mass-assignment tests per section endpoint: ownership scoping, field allowlists, pagination caps | P0 | Other user's section id returns 404/403; unknown fields ignored |
| P4 | Analytics privacy (FR-08): hash/truncate IPs, retention window, aggregate-only export | P1 | Stored IPs are truncated/hashed; rows older than retention purged |
| P5 | Public-profile scraping controls: rate limits, robots directives, "hide from search engines" option | P1 | Burst requests throttled; opt-out reflected in page meta |
| P6 | Slug lifecycle: reservations, redirect history, impersonation guard, cooldown | P2 | Old slug redirects; reserved words blocked |

## 3. $1M-grade code plan

- **Aggregate profile API (P0):** one `GET /api/profile/me` returning all sections
  (ETag) instead of a client waterfall; writes use `If-Match` optimistic concurrency.
- **Schema-driven editor (P1):** one field schema shared by client validation and
  server validation; a new section becomes data, not three bespoke files.
- **Image service (P1):** backend Pillow pipeline producing thumb/medium/full variants,
  lazy loading and cache headers.
- **Tests (P0/P1):** serializer privacy matrix, section CRUD contract tests, editor
  component tests, upload pipeline tests.
- **Observability (P1):** log upload rejections; metric for profile completion funnel.

## 4. UX plan (3001 design)

- **Completeness meter + guided checklist** deep-linking to each missing section.
- **Autosave** with debounce, per-section save status, and a dirty-state guard when
  navigating away.
- **Drag-and-drop ordering** of sections; inline preview; "view as visitor" toggle.
- **Share sheet:** copy link, QR code, per-shareable-profile analytics.
- **Public profile** in the 3001 typography; owners see edit affordances inline,
  visitors see none.
- **Forms:** fieldset/legend grouping, `aria-describedby` errors, error summary,
  mobile-first layout, dark mode.

## 5. Test plan

- Backend: serializer privacy matrix, IDOR matrix for each section module, upload
  pipeline, slug redirects.
- Frontend: editor schema rendering, autosave debounce, share sheet, public/owner views.

## 6. Milestones

| Milestone | Contents | Exit criteria |
|---|---|---|
| M1 | P1–P3 | Privacy matrix and IDOR suites green |
| M2 | Aggregate API + schema-driven editor | Profile loads in one request |
| M3 | UX completeness/share/a11y, P4–P5 | axe clean on profile pages |
