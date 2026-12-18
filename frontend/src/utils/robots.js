/**
 * Per-page robots directive.
 *
 * robots.txt cannot express per-profile rules, so a public profile that its
 * owner hid from search sets noindex here instead.
 */
export function setRobotsMeta(indexable) {
  if (typeof document === "undefined") return;
  let tag = document.querySelector('meta[name="robots"]');
  if (!tag) {
    tag = document.createElement("meta");
    tag.setAttribute("name", "robots");
    document.head.appendChild(tag);
  }
  tag.setAttribute("content", indexable ? "index,follow" : "noindex,nofollow");
}
