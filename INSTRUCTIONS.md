# INSTRUCTIONS

> Working rules for Sania and for any AI coding agent on RecruAI.
> Context lives in `CONTEXT.md`; keep this file about **how to work**.

## 0. Golden rules (non-negotiable)

1. **Do not push until Sania explicitly asks.** Commit locally if needed, never `git push`.
2. **Never push to `main`, a production branch or a production tag.** Production deploys
   from `main` through CI after manual approval; an agent must never trigger that. Work
   on a feature branch and target `underdev`.
3. **Never add another AI as co-author** of a commit or PR (no `Co-authored-by` naming an
   AI, no AI in the author field). The author is Sania only.
4. **Always think of the bigger picture** before changing code: how it fits the product,
   the architecture, existing patterns and the design direction.
5. **Always test each feature** you add or change before calling it done.
6. **Use pytest for backend testing** (Sania calls it "pydist"). Prefer fast, focused runs
   over the whole suite while iterating; run the relevant suite before finishing.

## 1. Design direction (decided)

- **Hybrid, decided per page.** Feed page decision: use the 3001 redesign's brand
  palette (green `#00873E` + gray family), typography (Geist / Instrument Serif) and
  **navbar**, but keep the **rest of the design** from the `underdev` build (port 3000).
- Rule of thumb: `origin/feature/pr-review-branch` (3001) = brand tokens, theme system,
  navigation. `underdev` (3000) = page layout/content design, unless a page decision
  says otherwise.
- The full 3001 redesign (Peerlist-adapted, light + dark themes, `AppShell`,
  `stageshow`, Framer Motion) is the reference implementation for the brand layer; the
  branch is not merged into `underdev` yet, so check with Sania before large
  frontend restructuring.

## 2. Repository workflow

- Main integration branch: `underdev`. Production: `production` (protected, deploys via CI
  after manual approval). Create a feature branch off `underdev` for non-trivial work.
- **Before every push:** sync with `underdev` (fetch + merge it into your branch), and
  run the full backend suite (`pytest tests`). Never push on a red suite, and never
  push to `main`/`production`.
- Never commit `.env` files, keys, dumps, uploads, or `node_modules`.
- Keep migrations to **exactly one head**; CI enforces it
  (`scripts/check-migration-head.sh`).
- Update `CONTEXT.md` when architecture, deployment or product decisions change.

## 3. Running things

### Full dev stack (Docker for infra)
```bash
docker-compose up -d          # Kafka, Postgres (5433), Redis, LiveKit, Egress
cd backend && python -m backend.app      # API on :8000
cd frontend && npm start                 # UI on :3000
cd admin && npm run dev                 # admin on :5173
```

### Backend
```bash
cd backend
python -m venv .venv && .venv\Scripts\activate     # Windows
pip install -r requirements-dev.txt
flask --app backend.app db upgrade --directory backend/migrations
```

### Tests
```bash
# Backend (needs a real Postgres; TEST_DATABASE_URL must contain "test")
pytest backend/tests -q

# Frontend unit + e2e
cd frontend && npm run test:ci
cd frontend && npm run e2e
```

## 4. Coding conventions

### Backend (Flask)
- Keep the domain-blueprint structure under `backend/api/<domain>/`; register in
  `backend/api/__init__.py` and `backend/app.py`.
- One model per file in `backend/models/`, re-exported from `models/__init__.py`;
  always add a migration.
- Serializers: `to_dict()` for the owner, `to_public_dict()`/`to_search_dict()` for
  anyone else. Never leak email/phone/internal ids on public endpoints.
- Authorization: `@jwt_required()` + ownership scoping in the query, or
  `@org_permission_required(...)` for org resources. Re-read roles from the DB; never
  trust JWT claims for role decisions.
- Validate and sanitize input (`utils/security.py` helpers), keep the JSON error shape
  `{"error": ..., "code": ...}`, and add rate limits for expensive/auth endpoints
  (limits attach by endpoint name).
- Async side effects go through the outbox (`outbox_dispatch.py`), not ad-hoc threads.
- AI calls go through the provider manager (budget, usage tracking), never raw SDK
  clients in routes.
- Write "why" comments (the repo's strong convention), 4-space indent in new code.

### Frontend (React CRA)
- **Always lint, test and build frontend changes**: `npx eslint <touched files>`, `npm run test:ci`, and `npm run build` (it needs `REACT_APP_API_BASE_URL` and `REACT_APP_SOCKET_URL`). A change is not done until all three are green.
- Add routes in `App.js` as lazy imports; keep dynamic slug routes last.
- Use relative imports (aliases in `jsconfig.json` are unused).
- Use `utils/auth.js` helpers for API calls; don't hand-roll tokens. Access tokens stay
  in memory, refresh token stays in the HttpOnly cookie.
- The server is authoritative: localStorage auth flags are hints only.
- Prefer existing primitives; in the redesign world, reuse `components/ui`,
  `components/motion`, `AppShell`/`OrgAppShell` and theme tokens instead of one-off styles.

### Admin
- Superadmin-only features belong in `admin/` against `/api/admin/*`, protected with
  `@superadmin_required` server-side.

## 5. Security rules

- Secrets only via environment variables (`.env` is gitignored; templates are
  `.env.example`). Never hardcode keys, tokens or credentials.
- File uploads: extension allowlist, size cap, path-traversal check (existing helpers).
- Treat AI output as untrusted: sanitize before rendering markdown/HTML.
- Don't log PII, tokens, OTP codes or full request bodies.
- Use parameterized queries / the ORM; no string-built SQL.
- When touching auth, cookies, uploads or payments, add tests for the abuse cases,
  not just the happy path.

## 6. Definition of done

- [ ] Feature works end-to-end in the UI (candidate + org paths where relevant).
- [ ] Backend tests added/updated and passing (pytest).
- [ ] Frontend tests updated when behavior changed.
- [ ] Migration added and single head intact (if models changed).
- [ ] No secrets, no debug leftovers, no `console.log` noise.
- [ ] Authz checked for every new endpoint (owner + role matrix).
- [ ] UX states covered: loading, empty, error, success; dark mode + reduced motion if UI.
- [ ] Documentation updated if behavior/architecture changed.
- [ ] Nothing pushed unless Sania asked.

## 7. Where to find things

| Need | File |
|---|---|
| Product & architecture context | `CONTEXT.md` |
| Deployment | `docs/DEPLOY_TOPOLOGY.md`, `docs/DEPLOY_RUNBOOK.md` |
| Security backlog | `SECURITY_TODO.md`, `docs/SECURITY_PERFORMANCE_REVIEW.md` |
| Free beta / billing policy | `docs/FREE_BETA.md` |
| CVAI roadmap | `CVAI_TODO.md`, `docs/cvai-journey.md` |
| Hardening plans | `plans/` |
