# RecruAI — Project Context

> Shared context for coding agents and humans. Facts verified against the `underdev`
> tree on 2026-12-10. When architecture or product decisions change, update this file.

## 1. What RecruAI is

RecruAI is **MenteE's AI-powered hiring and interview platform** — "Asia's best AI job
portal, built for Pakistan, expanding across the Gulf" (marketing claim; treat it as
aspirational). It serves both sides of hiring:

**Candidates (individuals)**
- Job discovery with AI matching, saved jobs, applications tracking
- CV optimization (AI rewrites, ATS-style feedback, keyword suggestions) and a resume builder
- AI mock interviews and practice sessions (text, voice, video)
- Career coaching ("CVAI" internally): skills, quizzes, guided projects, mentorship plans
- Shareable public profile with analytics, notifications, settings

**Organizations (recruiters)**
- Job posts, candidate search, hiring pipeline (applied → screening → interview → offer → hired)
- Interview management, AI screening agents, team roles, analytics, billing

**Platform operators** use a separate superadmin dashboard (`admin/`).

Billing is deliberately disabled during the free beta: the upgrade endpoint returns
410 `billing_disabled`. Subscriptions are granted by admins (`scripts/grant_subscription.py`).
Trial length is 30 days (`backend/constants.py`).

## 2. Company context

- **MenteE** (menteeai.org) is the parent company. Portfolio nomenclature in older docs
  mentions cvAI/pptAI/vidAI/docxbox, but internally **CVAI is the candidate
  capability/coaching system inside RecruAI**, not a separate product (`CVAI_TODO.md`,
  `docs/cvai-journey.md`). Older docs like `progress.md` conflate the two.

## 3. Tech stack

| Layer | Stack |
|---|---|
| Backend | Python 3.14, Flask 3.1 (app factory), SQLAlchemy 2.0 (<2.1 pinned), Flask-Migrate/Alembic, Flask-JWT-Extended, Flask-SocketIO (`threading`), Flask-Limiter, Flask-Talisman, Flask-Cors |
| Database | PostgreSQL 15 + pgvector |
| Cache / realtime | Redis (cache, JWT blocklist, rate limits, Socket.IO message queue) |
| Event bus | Kafka (confluent-kafka), transactional outbox pattern |
| Background work | APScheduler worker + outbox worker (no Celery) |
| AI | Provider abstraction: Groq (default LLM), OpenAI, OpenRouter; embeddings via HuggingFace Space / OpenAI / OpenRouter |
| Video | Self-hosted LiveKit + Egress (optional `video` profile) |
| Email | Resend |
| Observability | Sentry (optional), request IDs, security logger |
| Frontend | React 18, CRA 5 (`react-scripts`), React Router 7 (v6 API style), Tailwind 3, Socket.IO client, LiveKit components |
| Admin | Vite + React 19 SPA (separate Vercel project) |
| Infra | Docker Compose, nginx, certbot; AWS EC2 + RDS; Vercel for frontend/admin |

## 4. Repository map

```
RecruAI/
├── backend/            Flask API (see §5)
│   ├── api/            blueprints per domain: auth, org, interviews, profile, admin, ...
│   ├── models/         64 SQLAlchemy models, one per file
│   ├── migrations/     Alembic revisions (51, single head enforced in CI)
│   ├── rag/            RAG subsystem (vector store models, tools)  [not wired in]
│   ├── recommendations/ matching subsystem (pgvector embeddings)
│   ├── mentorship/     CVAI mentorship plan generator
│   ├── mock_interview/ CVAI mock interview engine
│   ├── scheduler.py    APScheduler job definitions (one worker, advisory locks)
│   ├── outbox_worker.py / outbox_dispatch.py  durable async events
│   ├── ai_providers.py / ai_service.py         LLM/embedding abstraction
│   └── tests/          pytest integration suite (22 files, 111 tests)
├── frontend/           React CRA app (see §5)
│   └── src/
│       ├── pages/      106 route pages (individual, organization, cvai, page manager)
│       ├── components/ shared UI, layouts, interviews, auth, marketing sections
│       └── utils/      auth/fetch wrapper, socket, cvai client, timezone, ...
├── admin/              Superadmin dashboard (Vite + React 19)
├── mlservices/         Local embedding playground (Gradio) — NOT used in production
├── nginx/              Reverse-proxy configs (template used in production)
├── scripts/            29 ops/seed/backfill/check scripts
├── docs/               Deployment, security, backup, CVAI journey, audit HTML
├── plans/              Design/implementation plans (RAG, this hardening plan)
├── docker-compose*.yml dev / aws / vps / legacy prod overlay
└── .github/            deploy.yml, check-migrations.yml, dependabot, Copilot chatmodes
```

## 5. Architecture

### Backend
- **App factory**: `backend/app.py` → `create_app()`. Registers middleware
  (ProxyFix, request IDs), JWT handlers, Redis, Socket.IO, Kafka producer/consumer,
  rate limiter, Talisman CSP, CORS, blueprints, JSON error handlers, health routes,
  CLI commands.
- **API modules** (`backend/api/<domain>/`): `auth` (registration, OTP verification,
  login, refresh sessions, password reset), `org` (pages, posts, applications, pipeline,
  agents, analytics), `interviews` (CRUD, messages, analysis, AI chat, LiveKit video),
  `profile` (20+ profile sections, uploads, shareable profiles, public slugs),
  `ind` (saved/applied jobs, follows, analytics), `recommendations` (matching/search via
  pgvector), `search`, `notifications`, `mentorship`, `mock_interviews`, `projects`,
  `quizzes`, `subscription`, `billing` (metadata only; no payment gateway), `users`,
  `admin`, `health`, `system_issues`.
- **Auth model**: 15-min access JWT (sent as `Authorization: Bearer`, kept in memory by
  the frontend), opaque refresh token in an HttpOnly cookie with rotation, reuse
  detection and token-family revocation. Roles: `individual` | `organization` account
  kind, `is_superadmin` platform flag, and org team roles (Admin/HR/Manager/Interviewer/
  Viewer/Employee) with a permission matrix in `utils/org_permissions.py`.
- **Async**: Redis + Kafka + Socket.IO for realtime; APScheduler (single instance,
  advisory-locked) for scheduled jobs; transactional outbox for email/Kafka/
  notifications with retries and dead-letter.
- **AI**: `ai_providers.py` manager with budget wrapper (`AIBudgetError` → HTTP 402),
  token usage tracking per user/org.
- **Data**: 64 tables re-exported by `models/__init__.py`, serializers
  `to_dict`/`to_public_dict`/`to_search_dict`. Alembic migrations; exactly one head
  enforced by `scripts/check-migration-head.sh`.

### Frontend
- Single-route-table in `frontend/src/App.js` (~914 lines), every page lazy-loaded,
  each page owns its layout shell. No Redux/Zustand/React Query: Context + local state.
- **API access**: no centralized client. `utils/auth.js` monkey-patches `window.fetch`
  to add credentials + bearer token, single-flight refresh on 401, and a
  `recruai:rate-limited` event on 429. Pages call `fetch` directly (~268 call sites).
- Auth hints in localStorage (`isAuthenticated`, `authRole`, `authPlan`); the server is
  authoritative via `/api/auth/me` (90 s in-memory cache + single-flight).
- Socket.IO singleton in `utils/socket.js` (websocket transport, token in handshake).

### Admin
- Separate SPA for superadmins only. Talks to `/api/admin/*` with in-memory access
  token + cookie refresh. Pages: overview, users, organizations, plans, AI providers,
  outbox, content.

### Deployment
- **Production**: single EC2 box (t3.small, 2 GB + swap) running nginx, gunicorn API,
  scheduler, outbox worker, Redis, Kafka, optional LiveKit/Egress; PostgreSQL on RDS;
  frontend and admin on Vercel. `docs/DEPLOY_TOPOLOGY.md` is authoritative.
- **VPS/Lightsail variant**: `docker-compose.vps.yml` with local Postgres.
- **Dev**: `docker-compose.yml` (Kafka, Postgres on 5433, Redis, LiveKit, Egress) +
  backend/frontend run locally.

## 6. Design direction (decided)

**Hybrid, decided per page.** Current decision for the **feed page**: keep the 3001
redesign's brand palette (green `#00873E` + the gray family) and typography
(Geist / Instrument Serif), and keep its **navbar**, but keep the **rest of the design**
from the `underdev` build (port 3000).

Practical rule: `origin/feature/pr-review-branch` (3001) is the source for brand
tokens, the theme system and navigation; `underdev` (3000) is the source for page
layout/content design unless a page decision says otherwise.

For reference, the full 3001 redesign is a "Peerlist-adapted" visual language:
semantic color tokens with light **and dark** themes, `AppShell`/`OrgAppShell`
(3-column social shell + mobile bottom nav), a `stageshow` design kit, and a Framer
Motion layer with reduced-motion support. The `underdev` UI is monochrome charcoal,
burnt-orange hue knob, light-only, top navbar.

## 7. Branches, ports, environments

Remote branches: `production` (server, protected, deploys via CI), `underdev`
(active integration), `dev`, `development`, `waitinglist`, `backup`, plus feature
branches (e.g. `feature/pr-review-branch` = redesign, `copilot/*`, dependabot).

Local dev ports: frontend **3000**, backend **8000** (`PORT`, dev default in
`config.py`), admin **5173**, Postgres **5433** via compose (some env files still say
5432), Kafka **9092**, Redis **6379**, LiveKit **7880/7881**.

Production URLs: `recruai.menteeai.org` (frontend), `api.recruai.menteeai.org` (API),
admin on its own Vercel origin.

## 8. Testing

| Area | Framework | Location / command |
|---|---|---|
| Backend | pytest (needs real Postgres + pgvector) | `backend/tests`, `pytest backend/tests -q` |
| Frontend unit | Jest via CRA | `frontend/src/__tests__`, `npm run test:ci` |
| Frontend E2E | Playwright (chromium) | `frontend/e2e`, `npm run e2e` |
| Admin | none | lint + build in CI |

CI (`deploy.yml` validate job): pip-audit, migration head check, pytest, frontend
`npm audit` + tests + build, admin lint + build, Playwright smoke. Deploy runs on push
to `production` after manual approval.

## 9. Documentation index & currency

| Doc | Status |
|---|---|
| `docs/DEPLOY_TOPOLOGY.md`, `docs/DEPLOY_RUNBOOK.md` | Authoritative for deployment |
| `docs/BACKUP_RESTORE.md`, `docs/BRANCH_PROTECTION.md`, `docs/EMAIL_DNS.md` | Current |
| `docs/SECURITY_PERFORMANCE_REVIEW.md` (Oct 2026) | Current findings; open items |
| `docs/production-readiness-audit.html` | Snapshot: 58/100, "free beta after external gates" |
| `SECURITY_TODO.md` | Real audit log; HIGH/MED/LOW fixed, INFO items open |
| `docs/FREE_BETA.md` | Current billing policy |
| `IMPLEMENTATION_TODO.md`, `CVAI_TODO.md` | Partly stale / self-inconsistent |
| `progress.md`, `DOCKER_SETUP.md`, `setup.md` | **Stale** (old Railway/Vercel, old ports) |
| `MENTEE_PRODUCT_COPY.md` | Marketing copy; claims explicitly aspirational |
| `SECURITY_IMPLEMENTATION.md` | Generated artifact; prefer SECURITY_TODO.md |

## 10. Known gotchas

1. Dev DB port mismatch: compose publishes **5433**, many env files say 5432.
2. `run_app.bat/sh` are stale (legacy `docker-compose`, port 5000, wrong services).
3. `rag_bp` is never registered and RAG vector tables have no migration.
4. Duplicate `/api/health` route in `app.py` and `api/health/routes.py`.
5. `Config` `@property` values become property objects in `app.config` — don't read
   them with `config.get(...)`; instantiate `Config()` instead.
6. Role checks must be re-read from the DB, never trusted from JWT claims.
7. Rate limits attach to endpoints **by name**; renames silently drop limits
   (logged as warnings; `test_rate_limits.py` guards).
8. Uploads are local-disk by default (`backend/uploads`, served from
   `/uploads/<path>`; private files via signed `/api/files/<token>`). With
   `UPLOAD_STORAGE=s3` (+ `UPLOAD_S3_*`) the same routes redirect to
   S3-compatible storage, which is what lets API replicas run without a shared
   filesystem.
9. `TEST_DATABASE_URL` must point at a real Postgres and contain "test" in the DB or
   schema name.
10. Frontend `engines` requires Node >= 22.22; CI uses Node 22.
11. `/organization/*` legacy routes must stay above `/:slug` in the router.
12. Billing is disabled by design; `billing_disabled` (410) is expected, not a bug.
13. Recommendation embeddings are refreshed asynchronously: profile/job writes
    enqueue `embedding_refresh_queue` rows in the same transaction, and the
    `embedding_refresh` scheduler job (5 min) drains them. Saves never call the
    embedding provider inline; failed refreshes back off and stop after 5 tries,
    and the next edit resets the row.

## 11. Where to start reading

- Product story: `MENTEE_PRODUCT_COPY.md` (§1) and `docs/FREE_BETA.md`.
- Backend: `backend/app.py` → `backend/api/auth/session.py` → `backend/config.py`.
- Frontend: `frontend/src/App.js` → `frontend/src/utils/auth.js`.
- Ops: `docs/DEPLOY_TOPOLOGY.md` → `docker-compose.aws.yml` → `.github/workflows/deploy.yml`.
- Agent workflow rules: `AGENTS.md` → `INSTRUCTIONS.md`.

## 12. Glossary

| Term | Meaning |
|---|---|
| CVAI | Internal name for candidate capability/coaching (skills, quizzes, projects, mentorship, mock interviews) |
| Page Manager | Company back-office inside an individual account (`/page/*`) |
| Outbox | Durable event queue (email, Kafka, notifications) with retries/dead-letter |
| Stageshow | The redesign's self-contained TypeScript design kit for stage/window/phone mockups |
| Rail | Right-hand context column in the redesign's app shell |
| Superadmin | Platform operator with access to the `admin/` dashboard |
