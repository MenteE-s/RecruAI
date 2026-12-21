import { FiAlertTriangle, FiRefreshCw } from "react-icons/fi";

/**
 * The error state of a screen: what failed, in human words, and a retry.
 *
 * `role="alert"` announces it when it appears. Prefer this over a bare
 * console.error or an empty list, which reads as "there is nothing here".
 */
export default function ErrorState({
  title = "Something went wrong",
  message,
  onRetry,
  retryLabel = "Try again",
  className = "",
}) {
  return (
    <div
      role="alert"
      className={`flex flex-col items-center justify-center gap-2 border border-red-200 bg-red-50 px-6 py-10 text-center ${className}`}
    >
      <FiAlertTriangle aria-hidden className="h-6 w-6 text-red-500" />
      <h3 className="text-sm font-semibold text-red-800">{title}</h3>
      {message ? <p className="max-w-md text-xs text-red-700">{message}</p> : null}
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          className="mt-2 inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-white px-4 py-2 text-xs font-medium text-red-700 hover:bg-red-100"
        >
          <FiRefreshCw aria-hidden className="h-3.5 w-3.5" /> {retryLabel}
        </button>
      ) : null}
    </div>
  );
}
