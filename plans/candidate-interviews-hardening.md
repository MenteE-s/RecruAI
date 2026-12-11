# Candidate AI Interviews & Practice Hardening Plan

> Part of the candidate experience hardening set. Overview and cross-cutting
> foundations: `candidate-experience-hardening-plan.md`. Design direction: the 3001
> redesign (`origin/feature/pr-review-branch`).

**Scope:** AI interviews (text/voice/video), LiveKit video rooms, recordings, analysis
reports, practice sessions, CVAI mock interviews, AI agents, conversation memory.
**Priority:** P0 = before next production/beta exposure · P1 = next milestone · P2 = later.

## 1. Current state (verified)

- `InterviewRoom` (text/voice/video), `TextInterview` chat UI, `VideoRoom` (LiveKit
  components lazy-loaded), `ThinkingDisplay`, analysis pages
  (`/in/interviews/:id/analysis`), practice dashboard/room.
- Backend: `backend/api/interviews` (CRUD, messages, analysis, AI chat, video token/
  recording/webhook), CVAI mock interviews (`backend/api/mock_interviews`), AI agents,
  conversation memories/messages, token usage tracking, `AIBudgetError` → HTTP 402.
- AI providers: Groq (default), OpenAI, OpenRouter through `backend/ai_providers.py`
  with a budget wrapper; LiveKit + Egress for video; `VIDEO_ENABLED` gates video.
- Known review finding: public recordings (FR-01, HIGH) when video is enabled.

## 2. Security plan

**Threat model:** unauthorized access to recordings/transcripts, prompt injection via
candidate answers or CV text, model-output XSS, LiveKit token abuse, budget/token
abuse, PII retention, provider key leakage.

| ID | Task | Priority | Acceptance criteria |
|---|---|---|---|
| I1 | Recording access control (FR-01): signed URLs, authz per owner/org, retention policy, no public buckets | P0 | Anonymous or foreign-user URL returns 401/404; retention job deletes expired files |
| I2 | Prompt-injection defense: delimit untrusted text, keep system prompts server-side, sanitize model output, no tools reachable from candidate text | P0 | Adversarial transcript ("ignore instructions…") cannot change agent behavior in tests |
| I3 | LiveKit: least-privilege short-TTL tokens, webhook signature verification, private recording storage | P1 | Expired/wrong-room token rejected; forged webhook rejected |
| I4 | Budget abuse: per-user allowance, endpoint limits, provider kill switch, keys never shipped to client | P1 | Exceeding allowance returns 402; client bundle contains no provider keys |
| I5 | Consent & retention: recording notice, transcript retention window, deletion integrated with account deletion | P1 | Deleted account leaves no transcripts/recordings |

## 3. $1M-grade code plan

- **Reliability (P0):** provider fallback chain, explicit timeouts, streaming with
  backpressure, idempotent message persistence, outbox-driven analysis jobs,
  reconnect-safe Socket.IO.
- **Evaluation (P0):** golden transcripts, rubric-scoring regression tests, bias and
  fairness review, human-in-the-loop for adverse decisions, explainable reports
  (EU AI Act-style transparency), versioned prompts.
- **Cost (P1):** per-interview token accounting dashboard, caching, hard caps.
- **Tests (P1):** mocked providers, budget exhaustion, socket reconnect, video token
  authz, webhook forgery.

## 4. UX plan (3001 design)

- **Pre-flight:** mic/cam/network check, consent screen, countdown, reconnect/resume.
- **During:** captions and transcript, talk-vs-type toggle, autosaved answers, clear AI
  "thinking" states (`ThinkingDisplay`), graceful degradation when video is disabled
  (`REACT_APP_VIDEO_ENABLED`).
- **After:** structured feedback report with rubric scores, strengths, gaps and next
  practice steps; link to practice drills.
- **Practice:** hints and difficulty levels; mock interview bank.
- Reduced motion, mobile support, dark mode.

## 5. Test plan

- Backend: prompt-injection corpus, recording authz, budget errors, webhook signature,
  token TTL/room scoping, deletion cascade.
- Frontend: pre-flight states, reconnect banner, report rendering, practice flow.

## 6. Milestones

| Milestone | Contents | Exit criteria |
|---|---|---|
| M1 | I1–I2 | Recording and injection tests green |
| M2 | Evaluations + reliability | Golden-transcript suite passes; fallback verified |
| M3 | UX report & practice flow | Usability test on "complete a mock interview" passes |
