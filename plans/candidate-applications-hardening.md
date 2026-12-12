# Candidate Applications & Tracking Hardening Plan

> Part of the candidate experience hardening set. Overview and cross-cutting
> foundations: `candidate-experience-hardening-plan.md`. Design direction: the 3001
> redesign (`origin/feature/pr-review-branch`).

**Scope:** applying to jobs, application status tracking, withdrawals, interview
scheduling hand-off, notifications for candidates; org-side pipeline where it affects
the candidate record.
**Priority:** P0 = before next production/beta exposure · P1 = next milestone · P2 = later.

## 1. Current state (verified)

- `applications` model plus saved/applied endpoints in `backend/api/ind`; org pipeline
  pages (`/org/pipeline`, `/org/jobs/:id`) with hiring actions; interview scheduling;
  notifications delivered through the transactional outbox (email/Kafka/Socket.IO).
- Org permissions enforced with the role matrix (`backend/utils/org_permissions.py`);
  interview decision history is already audited (`interview_decision_history`).

## 2. Security plan

**Threat model:** unauthorized status changes (candidate→offer, cross-org), resume
attachment leakage (public `/uploads`), duplicate/replayed applies, notification
payload leakage, lost updates from concurrent edits.

| ID | Task | Priority | Acceptance criteria |
|---|---|---|---|
| AP1 | Transition authorization + audit: candidate only withdraws own; org transitions require the pipeline permission; every change recorded | P0 | Matrix test per role × transition; history row per change |
| AP2 | Resume/attachment storage through the private upload pipeline; signed access only | P0 | Guessing an upload URL without a signature returns 401/404 |
| AP3 | Duplicate-application prevention (unique constraint or idempotency key) + rate limits on apply/withdraw | P1 | Double-submit creates one application; burst throttled |
| AP4 | Notification payloads carry no internal notes or third-party PII | P1 | Outbox payload review test |

## 3. $1M-grade code plan

- **Explicit application state machine (P0):** states applied → screening → interview →
  offer → hired / rejected / withdrawn, an allowed-transition table, transactional
  updates, and an outbox event per transition. Mirror the existing decision-history
  pattern.
- **Idempotent consumers (P1):** outbox handlers safe under at-least-once delivery;
  counts computed from aggregates, never client math.
- **Concurrency tests (P1):** double apply, two recruiters moving the same card,
  withdraw-vs-offer race.
- **Observability (P1):** funnel metrics (applied → interview → offer) and stuck-state
  alerts.

## 4. UX plan (3001 design)

- **Candidate tracker:** timeline/kanban per application with status history, next
  steps, reminders and interview links.
- **Withdraw** with confirmation and optional reason; re-apply guidance after rejection.
- **Org pipeline:** drag-and-drop with optimistic updates and undo, permission-aware
  disabled states, bulk actions where the matrix allows.
- **States:** empty "no applications yet" with suggested jobs, loading skeletons,
  error retry; mobile-first.

## 5. Test plan

- Backend: full transition matrix (allowed + forbidden), concurrency races, outbox
  event exactly once, attachment authz, notification payloads.
- Frontend: tracker rendering, optimistic pipeline move with rollback, withdraw confirm.

## 6. Milestones

| Milestone | Contents | Exit criteria |
|---|---|---|
| M1 | AP1–AP2 | Authz matrix and attachment tests green |
| M2 | State machine + outbox events | Every transition emits exactly one event |
| M3 | Tracker UX + pipeline polish | Usability test on "track my application" passes |
