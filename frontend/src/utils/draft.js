/**
 * Draft persistence for long-form inputs.
 *
 * An interview answer is expensive to lose to a reload or a crashed tab, so
 * it is mirrored into localStorage while typed and removed once sent. Best
 * effort by contract: private-mode storage or a full quota must never break
 * the page.
 */

const PREFIX = "recruai-draft:";
const MAX_DRAFT_CHARS = 20000;

export function draftKey(scope, id) {
  return `${PREFIX}${scope}:${id}`;
}

export function loadDraft(key) {
  try {
    return localStorage.getItem(key) || "";
  } catch {
    return "";
  }
}

export function saveDraft(key, text) {
  try {
    if (!text) {
      localStorage.removeItem(key);
      return;
    }
    localStorage.setItem(key, String(text).slice(0, MAX_DRAFT_CHARS));
  } catch {
    // Storage blocked or full: the draft is a convenience, not data of record.
  }
}

export function clearDraft(key) {
  try {
    localStorage.removeItem(key);
  } catch {
    // ignore
  }
}

export const MAX_DRAFT_LENGTH = MAX_DRAFT_CHARS;
