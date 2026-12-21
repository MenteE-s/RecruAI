/**
 * Clipboard and share helpers with honest fallbacks.
 *
 * `navigator.clipboard` is unavailable on insecure origins and can be denied;
 * the legacy execCommand path still works there. Callers get a boolean /
 * outcome instead of a success toast that may be a lie.
 */

export async function copyText(text) {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Fall through to the legacy path (insecure origin, permission denied).
  }
  try {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand("copy");
    area.remove();
    return ok;
  } catch {
    return false;
  }
}

/**
 * Prefer the native share sheet; fall back to copying the URL.
 *
 * Returns "shared" | "copied" | "cancelled" | "failed". A cancelled sheet is
 * not an error and must not be retried as a copy.
 */
export async function shareOrCopy({ title, text, url }) {
  if (navigator.share) {
    try {
      await navigator.share({ title, text, url });
      return "shared";
    } catch (error) {
      if (error?.name === "AbortError") return "cancelled";
      // Not supported after all, or denied: fall back to the clipboard.
    }
  }
  return (await copyText(url)) ? "copied" : "failed";
}
