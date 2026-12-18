# Google Sign-In

How "Continue with Google" works and how to configure it.

## Flow

The SPA gets a Google **ID token** from Google Identity Services (GIS) and posts it
to the API. The backend verifies it against Google's public JWKS and then issues
the same session as a password login (15-min access JWT + rotating refresh cookie).

```
Browser (GIS button) ──ID token──▶ POST /api/auth/google
                                     ├─ verify RS256 signature (cached JWKS)
                                     ├─ check aud = GOOGLE_CLIENT_ID, iss, exp
                                     ├─ require email_verified
                                     ├─ resolve auth_identities by Google `sub`
                                     ├─ else link verified local account / create user
                                     ▼
                              access JWT + refresh cookie
```

No client secret is used or stored: this is ID-token verification, not the
authorization-code exchange.

## Configuration

| Where | Variable | Value |
|---|---|---|
| Backend (`backend/.env`) | `GOOGLE_OAUTH_ENABLED` | `1` to enable the endpoints |
| Backend (`backend/.env`) | `GOOGLE_CLIENT_ID` | OAuth client id (required when enabled) |
| Frontend (`.env.local` / Vercel) | `REACT_APP_GOOGLE_CLIENT_ID` | same client id; button hidden when unset |

## Google Cloud Console

1. Create an OAuth client ID of type **Web application**.
2. **Authorized JavaScript origins** (exact match, no trailing slash):
   `http://localhost:3000`, `http://localhost:3001`, and the production origin
   (`https://recruai.menteeai.org`).
3. No redirect URI is needed for this flow.
4. If the consent screen is in *Testing* mode, add each test account under
   **Audience → Test users**.

## Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/auth/google` | none | Sign in / sign up with an ID token |
| GET | `/api/auth/identities` | Bearer | List linked identities + `has_password` |
| POST | `/api/auth/google/link` | Bearer | Connect Google (email must match) |
| DELETE | `/api/auth/identities/google` | Bearer | Disconnect Google |

Rate limit: 10/min on the three POST/DELETE endpoints.

## Security rules encoded in the implementation

- The token signature, `aud`, `iss`, `exp` and `email_verified` are always checked.
- An existing **unverified** local account is never taken over by Google: the user
  must sign in with the password first (409 `link_requires_login`).
- Linking requires the Google email to equal the signed-in account's email, so a
  stolen session cannot attach an attacker's Google login.
- The last sign-in method cannot be removed (400 `last_auth_method`).
- Identities are keyed by Google's stable `sub`, never by email.

## Testing

- Backend: `pytest backend/tests/test_google_auth.py` (token verification with a
  locally generated RSA key, endpoint paths, linking, unlinking).
- Frontend: `npm run test:ci -- --testPathPattern "GoogleSignInButton|ConnectedAccounts"`.
- Manual: sign in at `/signin`, then Settings → Security → Connected accounts.

## Observability

Security events emitted through `log_security_event` (JSON logs, `security` logger):

| Event | Meaning |
|---|---|
| `google_login_success` | Session issued |
| `google_login_failed` | Token verification failed |
| `google_login_blocked` | Identity points at a missing/deleted user |
| `google_login_link_blocked` | Unverified local account refused takeover |
| `google_identity_linked` / `_unlinked` | Settings connect/disconnect |

Suggested alerts: a burst of `google_login_failed` from one IP, or any
`google_login_link_blocked` followed by a successful password login.

## Troubleshooting

| Symptom | Cause |
|---|---|
| `origin_mismatch` in the popup | origin missing in the OAuth client's authorized origins |
| Button does not appear | `REACT_APP_GOOGLE_CLIENT_ID` not set at frontend start (restart needed) |
| 404 `google_disabled` | `GOOGLE_OAUTH_ENABLED` not `1` on the backend |
| 401 `google_auth_failed` | expired/forged token, wrong client id, or unverified Google email |
| 409 `link_requires_login` | local account exists but is unverified |
| "Access blocked" from Google | consent screen in Testing and the account is not a test user |
