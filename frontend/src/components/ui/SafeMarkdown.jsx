import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

// Elements never rendered from untrusted markdown. Images are excluded so
// quoted content cannot load tracking pixels; media elements are excluded
// because they can fetch third-party URLs.
const DISALLOWED = ["img", "iframe", "video", "audio", "source", "object", "embed"];

/**
 * Render untrusted markdown (AI output, quoted user text) safely.
 *
 * react-markdown escapes raw HTML by default (no rehype-raw here) and its
 * default urlTransform strips javascript:/data: URLs; on top of that we drop
 * embedded media elements.
 */
export default function SafeMarkdown({ children, className }) {
  return (
    <div className={className}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        disallowedElements={DISALLOWED}
        unwrapDisallowed
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}
