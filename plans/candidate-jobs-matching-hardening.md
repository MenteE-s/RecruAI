# Candidate Job Discovery & Matching Hardening Plan

> Part of the candidate experience hardening set. Overview and cross-cutting
> foundations: `candidate-experience-hardening-plan.md`. Design direction: the 3001
> redesign (`origin/feature/pr-review-branch`).

**Scope:** job browsing/details, search, saved jobs, job alerts, company follows,
recommendations/matching (pgvector embeddings).
**Priority:** P0 = before next production/beta exposure · P1 = next milestone · P2 = later.

## 1. Current state (verified)

- Candidate pages `/in/jobs`, `/in/jobs/:slug`, `/in/jobs/alerts`; saved jobs and
  applied jobs in `backend/api/ind`.
- Matching subsystem `backend/recommendations/` with pgvector tables
  `recommendation_profile_embeddings`, `recommendation_job_embeddings`,
  `recommendation_agent_embeddings`; endpoints for job/profile/agent matching, search,
  explain, compare, embed.
- Universal search `backend/api/search` with privacy filtering; company follows;
  client helpers `frontend/src/utils/searchRanking.js`, `jobMeta.js`;
  `GlobalSearch` omnibox (debounced, abortable, keyboard nav).
- Known review findings: missing search indexes and N+1 queries (FR-06/FR-07);
  ILIKE wildcard escaping still open (INFO item in `SECURITY_TODO.md`).

## 2. Security plan

**Threat model:** scraping/enumeration of jobs and people, SQL/LIKE injection via
search params, IDOR on saved jobs, leakage of other users' data through explanation
endpoints, stale embeddings retaining deleted profile data, resource exhaustion via
huge page sizes.

| ID | Task | Priority | Acceptance criteria |
|---|---|---|---|
| J1 | Escape `%`/`_` in ILIKE inputs; allowlist sort/filter keys; cap page size | P0 | Searching `%` returns literal matches; `?limit=100000` clamped |
| J2 | Saved/applied jobs IDOR tests | P0 | Accessing another user's saved job returns 404/403 |
| J3 | Recommendation explain/compare must never return another user's profile fields | P0 | Contract test with two users asserts only own data in payload |
| J4 | Anti-scraping: rate limits and burst heuristics on job/search list endpoints | P1 | Automated burst gets 429; pattern logged |
| J5 | Embedding lifecycle: refresh on profile/job change, delete on account deletion | P1 | Deleted account leaves no embedding rows; changed profile re-embeds within one job cycle |

## 3. $1M-grade code plan

- **Search engine (P0):** Postgres full-text search + `pg_trgm` indexes, cursor
  pagination (replace offset where it hurts), query-plan regression tests, Redis cache
  for hot queries. Keep client ranking only for instant local filtering.
- **Matching evaluation harness (P0):** labeled job/profile pairs and offline metrics
  (nDCG/MRR) so embedding or prompt changes are measured, not guessed.
- **Embedding pipeline (P1):** outbox-triggered refresh, retries, dedupe and diversity
  in the feed, exposure logging for a future feedback loop.
- **Frontend performance (P1):** streamed/virtualized lists, `SmartSkeleton` loading,
  abortable debounced requests, retry with backoff.
- **Tests:** search ranking unit tests (exist), recommendation API contract tests, N+1
  guard via `test_query_counts.py` patterns.

## 4. UX plan (3001 design)

- **Facets:** country chips (Pakistan, UAE, Saudi Arabia, Qatar, Kuwait, Oman,
  Bahrain), salary, remote, seniority, company; filter state kept in the URL.
- **Match explanation:** "why this job" (skills overlap, location, salary fit) instead
  of an opaque score.
- **One-tap save/apply** from cards; job alerts create/edit/pause.
- **States:** empty, no-results with guidance, error with retry; relevance feedback
  (thumbs) to seed the eval set.
- **Keyboard-first search** consistent with `GlobalSearch`; mobile bottom-nav
  integration; dark mode.

## 5. Test plan

- Backend: search injection cases, pagination caps, saved-jobs authz, explain privacy,
  embedding cleanup on deletion, recommendation contract tests.
- Frontend: filter URL state, debounce/abort, card actions, empty states.

## 6. Milestones

| Milestone | Contents | Exit criteria |
|---|---|---|
| M1 | J1–J3 | Injection and IDOR suites green |
| M2 | Search indexes + eval harness | p95 search latency budget met; baseline nDCG recorded |
| M3 | Facets, explanations, alerts UX | Task-success test on "find and save a job" passes |
