# AGENTS.md

Instructions for AI agents working in this repository. Follow them every session.

Full context: `CONTEXT.md` · Working rules: `INSTRUCTIONS.md` · Plans: `plans/`

## Git

- **Do not push until Sania explicitly asks for it.** Commit locally if needed, but never `git push`.
- **Never push to `main`, a production branch or a production tag.** Production deploys from `main` through CI after manual approval; an agent must never trigger that. Work on a feature branch and target `underdev`.
- **Before every push:** sync with `underdev`, and run the full backend suite (`pytest tests`). Never push on a red suite.
- **Never add another AI as co-author** (no `Co-authored-by` trailers naming an AI, no AI in the commit author). The author is Sania only.

## Working style

- **Always think of the bigger picture** before making changes: how the change fits the product, the architecture and the existing patterns.
- **Always test each feature** you add or change before considering it done.
- **Always use pytest to run tests** (Sania calls it "pydist"). Prefer fast, focused test runs over slow full-suite runs when iterating.

## Design direction

- **Hybrid per page.** Feed page: keep the 3001 redesign's green brand, gray family, Geist/Instrument Serif fonts and navbar; keep the rest of the design from the 3000 (`underdev`) build. 3001 = brand/theme/nav source, underdev = page layout source unless decided otherwise.

## Repository conventions

- Integration branch: `underdev`; production: `production` (protected, deploy via CI).
- Backend: Flask blueprints under `backend/api/<domain>/`, one model per file, Alembic migrations must keep a single head.
- Frontend: React CRA, routes in `frontend/src/App.js`, API via `frontend/src/utils/auth.js` helpers.
- Never commit secrets, `.env` files, uploads or keys. Treat AI output as untrusted.
