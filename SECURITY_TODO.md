# Security Remediation TODO — RecruAI Audit 2026-09-20

> Source: read-only audit grouped CRITICAL/HIGH/MEDIUM/LOW/INFO. Do not expose secrets. Check off as fixed + verified.

## HIGH — Tenant isolation / IDOR (fix first)
- [x] H1 `GET /api/organizations/<id>` leaks contacts + all posts — `backend/api/org/organizations.py:523-546` — require manager or `to_public_dict()` + filter active posts
- [x] H2 `GET /api/posts/<id>` leaks drafts + `POST /view` unauth write — `backend/api/org/posts.py:337-362` — status check + auth + rate-limit
- [x] H3 `GET /api/profile/user/<id>` dumps any individual PII — `backend/api/profile/uploads.py:44-103` — require Application/Interview relationship like `users/routes.py:200-239`
- [x] H4 `GET /api/users` exposes `to_dict()` + filter oracle — `backend/api/users/routes.py:99-141`, `utils/pagination.py:12` — allowlist filters/sorts, minimal DTO
- [x] H5 `GET /api/public/<slug>` ignores `is_public=False` — `backend/api/profile/shareable.py:172-177` — enforce `is_public`
- [x] H6 JWT in localStorage + dual transport + weak CSP — `frontend/src/utils/auth.js:35,51`, `backend/config.py:49`, `backend/app.py:187-195` — cookie-only + remove unsafe-inline/eval
- [x] H7 Revocation fail-open + 2h token — `backend/app.py:99-106`, `utils/cache.py:192-208` — fail-closed + short access + refresh rotation
- [x] H8 Committed `.env.docker` with secrets — repo root — untracked (`git rm --cached`), `.env.docker.example` created, `.gitignore` allows `*.example`. STILL NEEDED: rotate any reused secrets, purge history with filter-repo (destructive, needs approval), enable gitleaks.
- [x] H9 Rate-limit gaps + no ProxyFix — `backend/app.py:233-248,159` — ProxyFix(x_for=1), default_limits 200/day+50/hour, fail-closed if limiter missing in prod, loud missing-endpoint warn, fixed recommendations ordering.
- [x] H10 Unpinned deps + EOL images — `backend/requirements.txt`, `frontend/Dockerfile*` — deduped, floored unpinned, removed unused eventlet, node:22 + nginx:1.27, USER node/nginx, frontend security headers, Redis URL redacted. STILL NEEDED: full `pip-compile ==` pins + `pip-audit/npm audit/trivy` in CI, docker build test.

## MEDIUM
- [x] M1 Email change without password — `backend/api/auth/email_change.py:27-106` — require password/fresh + notify old
- [x] M2 `POST /api/users` passwordless shadow — `backend/api/users/routes.py:144-197` — invite-only + OTP
- [x] M3 OTP unsalted SHA256 — `backend/utils/otp.py:26-27` — HMAC pepper/bcrypt
- [x] M4 RAG client filters — `backend/api/rag/routes.py:40-62`, `rag/tools/retriever.py:282-297` — server-side IDs only
- [x] M5 No password change/reset — missing route — add change/forgot + token_version
- [x] M6 Any user can create Organization — `backend/api/org/organizations.py:486-521` — restrict + rate-limit
- [x] M7 Intra-org privesc — `backend/api/org/organizations.py:662-723` — admin-only + allowlist roles
- [x] M8 `system-issues/stats` global leak — `backend/api/system_issues.py:174-210` — scope to me/admin
- [x] M9 Verbose `str(e)` + OTP logs — many routes, `extensions.py:48`, `email_service.py:236-247` — generic 500 + redact
- [x] M10 CORS/CSRF/cookie gaps — `backend/app.py:62,222,305-309` — validate origins, add X-CSRF-TOKEN, Secure/SameSite
- [x] M11 Docker root + exposed dev + missing frontend headers — `frontend/Dockerfile*`, `docker-compose.yml`, `nginx-frontend.conf`, `vercel.json` — USER, 127.0.0.1, headers
- [x] M12 HSTS opt-in + header conflict — `backend/app.py:196-330` — enforce in prod, unify DENY

## LOW
- [x] L1 Mass-assignment loops — `backend/api/profile/*.py` — ALLOWED_FIELDS allowlist
- [x] L2 `PUT /applications` no status allowlist — `backend/api/org/applications.py:258-284` — allowlist
- [x] L3 User enumeration — `authentication.py:47-74`, `registration.py:32-35` — uniform 401
- [x] L4 Socket token via query — `backend/api/sockets.py:33,77` — auth-only
- [x] L5 Email HTML injection via name — `backend/utils/email_service.py:110-192` — html.escape
- [x] L6 Kafka fan-out — `utils/kafka_service.py:50-84`, `kafka_consumer.py:74-111` — schema + allowlist
- [x] L7 Health/uploads probing — `backend/app.py:296-353` — minimal health, signed URLs

## INFO / Hardening (verify, keep good)
- [x] Escape `%_` in ilike, per-endpoint ALLOWED_SORT_FIELDS — 2026-12-15: shared `escape_like` used everywhere (search prefix ranking included), purge CLI matches email exactly, allowlists for users/posts/applications/interviews, page caps unchanged (`Pagination(max_per_page=100)`).
- [ ] Keep: lockout, role re-read, `_managed_org_ids`, OTP TTL/tries, upload magic-bytes
- [ ] Validate: FRONTEND_ORIGIN, Redis/Kafka ACLs, LLM PII redaction, Vercel headers, backup access

## Progress Log
- 2026-09-20: Audit completed, SECURITY_TODO.md created. Starting H1.
- 2026-09-20: H1 done (org details authz + per-requester cache). H2 done (post draft 404 + view guard + per-requester cache). H3 done (profile relationship check + generic 500). H4 done (users allowlist + minimal DTO + BLOCKED expansion + LIKE escape). H5 done (is_public enforced in model + route). H6-H7 partial done (CSP tighten, CORS validate + X-CSRF-TOKEN/PATCH, JWT HTTPONLY + LOCATION override, SESSION SAMESITE, frame DENY, revocation fail-closed). Frontend localStorage→cookie-only + refresh rotation deferred (breaking change, needs frontend auth rework).
- 2026-09-20: Checked (git diff + py_compile + venv import ok, fixed TODO.md collision → SECURITY_TODO.md). Tested (pagination escape, can_access, config JWT, app import, rate-limit warn fixed). Started H8-H10: H8 untracked + example + gitignore; H9 ProxyFix + defaults + ordering fixed. Next: H10 deps/Docker, then MEDIUM/LOW.
- 2026-09-20: H10 done + tested (py_compile + venv import ok, Docker FROM/USER verified, nginx headers verified). Yes, testing each batch: compile + import + targeted asserts. Next: MEDIUM/LOW batch.
- 2026-09-20: MEDIUM/LOW all done + tested. TIME/DATE overhaul done + tested: backend Z timestamps (utc_iso/utc_now_iso, 43 models + API layer), 2 TypeError crash fixes, join_date parse, UTC date.today, interview org/candidate timezones in payload, frontend parseUTC + DualTime side-by-side rollout (7 interview screens), deadline worldwide fix, selector hydrate + save-URL fix, dual-zone notification text. Uncommitted — awaiting push decision.
- 2026-09-20: Stuck-status fix: lazy auto-complete of overdue interviews on detail/list/upcoming reads (is_overdue/complete_overdue_interview, tested: stuck/future/terminal/None-duration). Root cause was disabled scheduler + crash-broken expiry sweep; scheduler stays off, reads now self-heal.
- 2026-09-20: Text-interview both-sides E2E proven live (mocked AI, self-cleaning fixtures): candidate 5/5, org 4/4, contractor detail ok but chat+conversation 403 → fixed ai_chat + conversation auth to TeamMember-aware (same rule as detail), re-tested 200/200. Uncommitted.
- 2026-12-15: Performance/privacy hardening batch (candidate-experience plan): FR-06 search indexes (pg_trgm GIN on people/company/job-location, stored generated `posts.search_vector` + GIN, queries now use it), FR-07 N+1 fixes (search jobs `contains_eager`, mentorship steps `selectinload`) with query-count tests, FR-08 analytics anonymization (IP truncated /24 or /48, UA dropped, referrer origin-only, owner payload stripped, 90-day retention job, old rows cleaned by migration), FR-05 URL fields restricted to http(s), FR-09 dead `sanitizeHtml` removed. Migration chain applied from zero to the new single head on a fresh database. Full backend suite green.
- 2026-12-16/17: Auth P1 batch: A4 (uniform OTP-request responses + timing floor; forgot-password already uniform; registration stays explicit by design), A5 (TOTP MFA backend + frontend: encrypted seed, `user_mfa`, login challenge, single-use recovery codes, step-up guard on password/email/session changes with `mfa_at` carried across refresh, MFA + sessions UI in Settings), A6 (session/device list + revoke by family, current-session cookie clear). AP3 (DB-unique application per candidate+job with dedupe migration). C4 (seed scripts refuse production). J3 (rate limits on public job/search/directory lists).
- 2026-12-18: A7 security alerting: burst-deduplicated emails (Redis INCR counters, one email per window) for failed logins, lockouts and refresh-token reuse; queued through the outbox so the request is never blocked; no Redis means no alert, never a broken login. Tests use fakeredis.
- 2026-12-18: P5 scraping controls: robots.txt disallows `/api/` and private shells; a public profile whose owner opted out of search gets `noindex,nofollow` (per-profile, since robots.txt is global); `/api/in/<slug>` rate-limited 60/min.
- 2026-12-18: AP4 (outbox notification payloads allowlisted to related-id columns; unsupported fields raise before writing) and J5 cleanup (account purge now removes agent embeddings keyed to deleted practice agents). The new purge test exposed and fixed a real bug: plan/shareable/agent id queries indexed `scalars()` results as rows and crashed whenever those rows existed.
- 2026-12-17: Supply chain + observability: `.env.vps.example` no longer contains the real RDS host; Dependabot now also covers `admin/` npm, GitHub Actions and Docker; `.gitleaks.toml` + `.gitleaksignore` + `secret-scan.yml` CI workflow added (local scan exits 0; three historical dev-value findings at `d1aabffa` are explicitly ignored as H8 debt); the frontend `ErrorBoundary` now reports crashes to `POST /api/client-errors` (rate-limited, size-capped, logged only, never stored). Remaining ops: rotate any reused key, purge history with approval, set up SPF/DKIM/DMARC.
- 2026-12-19: I5 consent & retention: video-room recording notice + consent checkbox already shipped; new `utils/interview_retention.py` wired into `retention_cleanup` deletes conversation/message transcript rows, clears practice-session transcripts (keeping scores/feedback) and deletes interview recording files (storage abstraction) one year after the interview, both windows env-overridable; account purge already removed these tables and recordings, now regression-tested (purge leaves no transcripts). Privacy policy states the window.
- 2026-12-19: C3 CV/AI prompt hardening: shared `redact_pii` (emails, URLs, phone numbers) in `utils/prompt_safety.py` replaces the private sanitizer in the recommendation generator; every prompt that embeds user/CV/profile/transcript text now carries `UNTRUSTED_GUARD` and delimits it with `wrap_untrusted` (recommendation explanations, search query expand/analyze, mentorship goal, mock-interview follow-up and feedback transcript, guided-project review submission, interview analysis). CV retention stays tied to account purge (resume files are private and deleted on purge; transcripts/recordings expire via I5); a DPA is a legal document outside the code. Tests: adversarial CV/transcript/submission cannot close the block or inject instructions, provider payloads carry placeholders instead of contact details. Full backend suite green.
- 2026-12-19: Image service: `utils/image_variants.py` generates width-capped WebP variants on demand (`/uploads/<path>?w=128|384|1024`), caches them beside the UUID-named original in the storage abstraction, never upscales, and falls back to the original on any failure; public uploads now carry `Cache-Control: immutable` and WebP is registered as a MIME type (it was served as octet-stream on Windows). Frontend helper `getUploadVariantUrl` adopted in the nav account chip and both search result lists. Tests: downscale + aspect ratio, generate-once/reuse, alpha, no upscale, unknown width fallback, private dirs still 404, cache headers. Full backend suite green; frontend ESLint/Jest/build green.
