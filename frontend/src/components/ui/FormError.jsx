import { cn } from "../../lib/cn";

/**
 * Inline form error summary.
 *
 * `role="alert"` makes an appearing message announced to screen readers;
 * give the fields the same `id` through `aria-describedby` so the error is
 * also tied to the input it came from.
 */
export default function FormError({ id, children, className }) {
  if (!children) return null;
  return (
    <div
      id={id}
      role="alert"
      className={cn(
        "mt-5 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm font-medium text-red-700",
        className
      )}
    >
      {children}
    </div>
  );
}
