# Candidate Auth & Accounts Hardening Plan

> Part of the candidate experience hardening set. Overview and cross-cutting
> foundations: `candidate-experience-hardening-plan.md`. Design direction: the 3001
> redesign (`origin/feature/pr-review-branch`).

**Scope:** registration, email OTP verification, login/logout, refresh sessions,
password reset/change, email change, lockout, MFA, session management, roles.
**Priority:** P0 = before next production/beta exposure · P1 = next milestone · P2 = later.

## 1. Current state (verified)

- 15-min access JWT, held in memory by the frontend (`frontend/src/utils/auth.js`);
  opaque refresh token in an HttpOnly cookie (`refresh_token`, path `/api/auth`),
  rotation on every use, reuse detection with a 10 s grace, family revocation
  (`backend/api/auth/session.py`).
- OTP email verification: HMAC-SHA256 hashes with a server pepper, 10 min TTL,
  5 wrong guesses, 60 s resend cooldown, 5/hour cap (`backend/utils/otp.py`).
- Login lockout 5 attempts / 15 min; bcrypt hashing; `token_version` revocation bumps
  on password change/reset; Redis JTI blocklist for logout (`backend/app.py:171-202`).
- Endpoint rate limits (login 10/min, register 5/min, OTP request 5/min, verify 10/min…)
  attached by endpoint name (`backend/app.py:416-514`).
- Roles: `individual` | `organization` account kind, `is_superadmin`, org team roles
  (Admin/HR/Manager/Interviewer/Viewer/Employee) in `backend/utils/org_permissions.py`.
- Not present: MFA, session/device list, breached-password screening.

## 2. Security plan

**Threat model:** credential stuffing, password spraying, OTP phishing/brute force,
refresh-token theft/replay, CSRF on cookie endpoints, session fixation, account
enumeration, lockout-as-DoS, XSS token exfiltration, MFA bypass.

| ID | Task | Priority | Acceptance criteria |
|---|---|---|---|
| A1 | CSRF/Origin hardening for refresh & cookie flows: verify `Origin`/`Referer`, require a custom header or double-submit token, audit `SameSite=None` in production | P0 | Requests with foreign Origin rejected; cookie flags asserted per env in tests |
| A2 | Breached-password screening (HIBP k-anonymity) at register and reset | P0 | Known-breached password rejected with a clear message; network failure fails open with a warning |
| A3 | Abuse-case test suite | P0 | Tests: refresh replay revokes the family, grace window works, lockout expires, OTP >5 attempts invalidates, cross-user token rejected, cookie flags |
| A4 | Enumeration audit on register/forgot/resend-OTP | P1 | Uniform response bodies and timing across existing/non-existing emails |
| A5 | MFA: TOTP first, passkeys later; step-up on password/email change, session revoke, org admin actions | P1 | Enroll/verify/recovery-codes flows; MFA required before sensitive mutations |
| A6 | Session/device management backed by refresh-token families (UA/IP already stored) | P1 | User can list and revoke sessions; revoke kills access + refresh immediately |
| A7 | Security alerting: counters + emails for failed logins, lockouts, refresh reuse | P2 | Metrics emitted; suspicious-login email sent once per event burst |
| A8 | Email deliverability: SPF/DKIM/DMARC (open items in `docs/EMAIL_DNS.md`); never log OTPs in prod (`ALLOW_DEV_OTP_LOG`) | P1 | DNS records verified; production logs contain no OTP codes |

## 3. $1M-grade code plan

- **Token lifecycle state machine (P0):** explicit states (issued → rotated → reused →
  revoked) with property-based tests: exactly one live token per family; any replay
  outside grace revokes the family; logout blocks the JTI and revokes the family.
- **Single frontend auth source of truth (P0):** `utils/auth.js` owns base URL,
  credentials, refresh single-flight and error mapping. localStorage auth flags remain
  first-paint hints only, never decision inputs.
- **Global error boundary + API error map (P0):** 401 expiry → redirect with `next`,
  423 lockout → countdown UI, 429 → toast with `Retry-After`.
- **Observability (P1):** counters for login success/fail by reason, lockouts, OTP
  sends, refresh reuse; alert thresholds documented.
- **Performance (P1):** one `/api/auth/me` verification per boot (90 s cache exists);
  assert no duplicate verify calls in tests.

## 4. UX plan (3001 design)

- **Signup/login:** inline requirement checklist, strength meter, show/hide, correct
  `autocomplete` values (`email`, `current-password`, `new-password`, `one-time-code`),
  submit spinner, human error messages.
- **OTP:** six boxes, paste of the full code, autofocus, visible resend countdown,
  success animation, "wrong code" shake without losing input.
- **Lockout:** countdown + "reset password" path instead of a dead end.
- **Forgot/reset:** clear expiry messaging, single-use link states.
- **Settings:** sessions list (device, location hint, last seen, revoke), MFA wizard
  with recovery codes download, password change with current-password confirmation.
- **Accessibility:** labelled fields, `aria-describedby` errors, error summary on
  submit, focus management, dark mode, reduced motion.

## 5. Test plan

- Backend: `test_auth_sessions.py` (extend), `test_password_reset.py`,
  `test_rate_limits.py`, new MFA and enumeration tests.
- Frontend: OTP component, auth context, redirect-with-`next` safety
  (`getSafeNextPath`), session list.
- E2E: register → OTP → login → logout → refresh; lockout round-trip.

## 6. Milestones

| Milestone | Contents | Exit criteria |
|---|---|---|
| M1 | A1–A3 | Abuse-case suite green; CSRF/Origin checks enforced |
| M2 | A5–A6 + all UX screens | MFA and session management shipped |
| M3 | A4, A7, A8 | Enumeration audit closed; alerting + email auth verified |
