# Google Sign-In Plan

> Adds "Sign in with Google" alongside the existing email + password auth.
> Design direction: the 3001 redesign. Context: `../CONTEXT.md`, rules: `../INSTRUCTIONS.md`.

**Goal:** candidates and org users can register/log in with their Google account in
one click, with the same session model as today (15-min access JWT + rotating refresh
cookie), without introducing account-takeover paths.

**Priority:** P0 = required for launch of the feature · P1 = next · P2 = later.

## 1. Current state (verified)

- Auth: email + password (bcrypt), mandatory email OTP verification, lockout,
  JWT access token in memory + opaque refresh cookie with rotation/reuse detection
  (`backend/api/auth/session.py`), `token_version` revocation, rate limits per endpoint.
- Users: `backend/models/user.py` (`role` individual/organization, `is_superadmin`,
  `email_verified`, `profile_slug`), refresh families in `refresh_tokens`.
- Frontend auth: `frontend/src/utils/auth.js` (fetch wrapper, single-flight refresh),
  `/signin` and `/register` pages with an OTP step.
- No OAuth/OIDC provider exists yet; no `google_sub` column or identities table.

## 2. Recommended architecture

Use **Google Identity Services (GIS)** in the SPA to obtain an **ID token**, and
verify it server-side. No client secret ever ships to the browser.

```
Browser (GIS button)  ──ID token──▶  POST /api/auth/google
                                        │ verify signature (Google JWKS, cached)
                                        │ check aud/iss/exp/email_verified
                                        │ find identity by google sub
                                        │ else link/create user (policy below)
                                        ▼
                                 issue access JWT + refresh cookie
```

Alternative (only if server-side consent is needed): authorization-code flow with
PKCE handled by the backend. Not needed for basic sign-in.

## 3. Security plan

**Threat model:** forged/replayed ID tokens, audience confusion (token from another
app), account takeover by linking to an existing unverified account, email-spoofing
(Google account with unverified email), CSRF on the callback, token stuffing,
enumeration through error messages.

| ID | Task | Priority | Acceptance criteria |
|---|---|---|---|
| G1 | Verify ID token server-side: signature against Google JWKS (cached with `kid` rotation), `aud` = our client id, `iss` = accounts.google.com/https://accounts.google.com, `exp`/`iat` window, `email_verified` must be true | P0 | Tampered/expired/wrong-audience token rejected with 401; unit tests with mocked JWKS |
| G2 | Account-linking policy: link by `sub` first; auto-link by email **only** if the existing account is email-verified and Google reports a verified email; otherwise require the user to log in first and link from settings | P0 | A Google login for an unverified local account never takes it over; test both paths |
| G3 | Rate limit `/api/auth/google` (per IP + per identity) like login; audit-log success/failure with request id; no enumeration in errors | P0 | Burst gets 429; identical generic error for unknown/failed cases |
| G4 | Store identities in a dedicated table (`auth_identities`: provider, provider_user_id, user_id, email, created_at, unique(provider, provider_user_id)) + migration | P0 | Unique constraint prevents duplicate identities; deleting a user cascades |
| G5 | New Google users: same onboarding as email signup (email considered verified by Google, profile completion, role individual), never auto-superadmin | P0 | Created user has `email_verified=true`, `role=individual`, `is_superadmin=false` |
| G6 | CSRF/state: not applicable for ID-token POST (bearer-style body), but keep Origin check on the endpoint; if code flow is ever added, enforce `state` + PKCE | P1 | Origin mismatch rejected |
| G7 | Link/unlink from settings: unlink requires a password or another identity; show connected accounts | P1 | Cannot remove last login method |
| G8 | Consent copy + privacy notice for Google profile data (name, email, picture); store only what is needed | P1 | Privacy policy updated; no Google tokens stored |

## 4. $1M-grade code plan

- **Backend**: new `backend/api/auth/google.py` registered alongside the other auth
  modules; reuse `_issue_tokens`/session helpers so Google and password logins behave
  identically (rotation, revocation, cookie flags). Keep verification in a small
  reusable `backend/utils/google_oidc.py` with a JWKS cache (TTL + `kid` lookup).
- **Config**: `GOOGLE_CLIENT_ID` (required when enabled), optional
  `GOOGLE_OAUTH_ENABLED` flag; document in `backend/.env.example`; fail closed when the
  flag is on but the client id is missing.
- **Frontend**: a single `GoogleSignInButton` component loading the GIS script lazily,
  handling one-tap + button, disabled/loading states, and error toasts; reuse the
  existing auth context and post-login redirect (`getSafeNextPath`).
- **Tests**: token-verification unit tests (valid, expired, bad signature, wrong aud,
  unverified email), integration tests for create/link/deny, rate-limit regression,
  frontend component test, Playwright smoke with a mocked GIS script.
- **Observability**: counters for google login success/fail by reason; no tokens in logs.
- **Docs**: update `CONTEXT.md` (auth section), `docs/` runbook entries for the Google
  Cloud console setup.

## 5. UX plan (3001 design)

- Button "Continue with Google" (official GIS branding) above the email form on both
  `/signin` and `/register`, with an "or" divider; dark-mode variant; keyboard focusable.
- One-tap prompt on the landing page (P2, only with consent copy).
- First-time Google users land on profile completion (headline, skills, resume) instead
  of an empty feed; returning users go straight to `/feed`.
- Errors: human messages ("That Google account couldn't be verified", "Sign in with
  your password first to link Google"), never raw Google error codes.
- Settings → Connected accounts: show linked identity with unlink (protected).

## 6. Milestones

| Milestone | Contents | Exit criteria |
|---|---|---|
| M1 | G1, G3, G4 + backend endpoint (feature-flagged) | Token-verification tests green; endpoint returns the same session as password login |
| M2 | G2, G5 + frontend button | New and existing-user paths tested; takeover tests green |
| M3 | G6–G8, UX polish, observability, docs | Playwright smoke green; Google Cloud setup documented |

## 7. Google Cloud setup (ops checklist)

1. Create OAuth client (Web application) in Google Cloud Console; authorized origins
   `http://localhost:3000` (dev) and the production Vercel domain; no redirect URI
   needed for the ID-token flow.
2. Set `GOOGLE_CLIENT_ID` in backend envs and frontend build envs (deploy secrets).
3. Verify the consent screen branding (app name RecruAI, logo, privacy policy URL).
4. Test with a Google account that has 2FA on, and one with an unverified email (must
   be rejected).

## 8. Open questions

1. One-tap on the landing page, or button only on auth pages for launch?
2. Should org users be allowed to sign in with Google, or candidates only at first?
3. Do we want "Sign in with Apple/GitHub" later (same identity table supports it)?
