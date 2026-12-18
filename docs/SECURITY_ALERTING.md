# Security alerting and event reference

> What the backend emits today, what is emailed, and what thresholds are worth
> alerting on once logs are shipped somewhere with metrics.

## 1. Event log

`log_security_event(event_type, user_id, ip_address, details, email)` writes one
structured line to the `security` logger. It is the source of truth for
detection; nothing sensitive (password, token, OTP code) is included.

Auth-relevant event types:

| Event | Meaning |
|---|---|
| `login_failed` | Wrong password for a real account |
| `login_attempt_locked_account` | Login attempt while the account is locked |
| `login_mfa_challenge` | Password accepted, second factor required |
| `mfa_login_failed` / `mfa_login_success` | Second-factor outcome |
| `mfa_enabled` / `mfa_disabled` / `mfa_step_up_failed` | MFA lifecycle |
| `refresh_token_reuse_detected` | Rotated token replayed outside the grace window; family revoked |
| `refresh_session_revoked` | A device was signed out from the sessions screen |
| `otp_sent` / `otp_request_unknown_email` / `otp_request_throttled` | OTP request outcomes |
| `otp_verify_failed` | Wrong or locked OTP |
| `password_reset_requested_unknown_email` | Reset requested for a non-account |
| `password_changed` / `password_change_failed` | Password mutations |
| `profile_slug_collision` / `profile_slug_changed` | Handle changes |
| `account_purged` / `deletion_*` | Account lifecycle |
| `client_error` | Frontend crash report (`POST /api/client-errors`) |

## 2. Emailed alerts

`backend/utils/security_alerts.py` sends at most **one email per burst** per
account, using atomic Redis counters (a burst window of 3600 s). Without Redis
nothing is sent - alerting never blocks authentication.

| Kind | Threshold | Email |
|---|---|---|
| `failed_login` | 5th event in the window | "Several failed sign-in attempts…" |
| `lockout` | 1 | "Your account was temporarily locked…" |
| `refresh_reuse` | 1 | "An old session token was replayed…" |

Emails are queued through the transactional outbox (`security_alert` kind), so a
mail outage never affects the login response.

## 3. Recommended metric thresholds

Once `security` logs are collected (Sentry, CloudWatch, Loki…), alert on:

- `refresh_token_reuse_detected` **> 0**: always worth a human look; it means a
  token family was revoked for theft.
- `login_failed` per IP **> 50 in 5 min**, or per account **> 10 in 15 min**:
  credential stuffing / spraying.
- `login_attempt_locked_account` spike: lockout-as-DoS or a targeted attack.
- `otp_request_unknown_email` **> 100 in 10 min**: enumeration sweep.
- `otp_verify_failed` per account **> 5 in 10 min**: OTP brute force (the code
  also locks after five wrong attempts).
- `mfa_step_up_failed` spike on one account: stolen access token.
- `client_error` spike after a deploy: a broken release, not an attack.
- Outbox `security_alert` dead-letter count **> 0**: alert delivery is broken.

## 4. What is intentionally not logged

- OTP codes (only in local dev with `ALLOW_DEV_OTP_LOG=1` + `FLASK_DEBUG=1`).
- Passwords, password hashes, refresh tokens, JWTs, TOTP seeds.
- Full request bodies.
- Other users' email addresses in public responses.

## 5. Related

- `SECURITY_TODO.md` - the audit backlog.
- `docs/SECURITY_PERFORMANCE_REVIEW.md` - the 2026-10 review.
- `backend/utils/security_alerts.py`, `backend/utils/security.py`.
