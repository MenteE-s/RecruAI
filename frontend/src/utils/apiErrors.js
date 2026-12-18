/**
 * One human message per API failure.
 *
 * Server-provided messages win (they are specific: "invalid credentials",
 * "already applied to this job"); this map only fills the gaps where a bare
 * status would otherwise leak into the UI, and gives a few codes consistent
 * wording across pages.
 */

const BY_CODE = {
  email_not_verified: "Verify your email first - we can resend the code.",
  invalid_mfa_code: "That code is not valid. Try again.",
  mfa_step_up_required: "Confirm your second factor to continue.",
  origin_not_allowed: "This request came from an untrusted origin.",
  refresh_reuse: "This session was already used. Please sign in again.",
  refresh_revoked: "This session was signed out. Please sign in again.",
};

const BY_STATUS = {
  0: "Network error. Check your connection and try again.",
  403: "You don't have access to that.",
  404: "Not found.",
  423: "Account temporarily locked. Try again in a few minutes.",
  429: "Too many requests. Wait a moment and try again.",
  500: "Something went wrong on our side. Try again.",
  502: "The service is temporarily unavailable. Try again.",
  503: "The service is temporarily unavailable. Try again.",
};

export function apiErrorMessage(error, fallback = "Something went wrong.") {
  if (!error) return fallback;
  if (error.code && BY_CODE[error.code]) return BY_CODE[error.code];
  if (error.message) return error.message;
  if (error.status !== undefined && BY_STATUS[error.status]) {
    return BY_STATUS[error.status];
  }
  return fallback;
}
