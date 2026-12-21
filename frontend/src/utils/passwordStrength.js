/**
 * Client-side mirror of the backend password policy, plus a strength hint.
 *
 * The backend is the authority (PASSWORD_MIN_LENGTH and the requirement
 * flags); this only shows the user where they stand before they submit.
 */

export const PASSWORD_RULES = [
  { id: "length", label: "At least 8 characters", test: (p) => (p || "").length >= 8 },
  { id: "upper", label: "One uppercase letter", test: (p) => /[A-Z]/.test(p || "") },
  { id: "lower", label: "One lowercase letter", test: (p) => /[a-z]/.test(p || "") },
  { id: "digit", label: "One number", test: (p) => /\d/.test(p || "") },
];

export function passwordChecks(password) {
  return PASSWORD_RULES.map((rule) => ({
    id: rule.id,
    label: rule.label,
    met: rule.test(password),
  }));
}

/** 0 (empty) to 5: every rule met, with a bonus for length + a symbol. */
export function passwordStrength(password) {
  if (!password) return 0;
  const score = passwordChecks(password).filter((check) => check.met).length;
  if (score === PASSWORD_RULES.length && password.length >= 12 && /[^A-Za-z0-9]/.test(password)) {
    return 5;
  }
  return Math.min(score, PASSWORD_RULES.length);
}

export const STRENGTH_LABELS = ["", "Very weak", "Weak", "Fair", "Good", "Strong"];

export function strengthTone(score) {
  if (score >= 5) return "bg-green-600";
  if (score === 4) return "bg-emerald-500";
  if (score === 3) return "bg-amber-500";
  if (score === 2) return "bg-orange-500";
  return "bg-red-500";
}
