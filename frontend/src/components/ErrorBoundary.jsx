import React from "react";
import { FiAlertTriangle } from "react-icons/fi";

/**
 * Catches render/lifecycle errors in the routed tree so a broken page shows a
 * recoverable message instead of a blank white screen.
 */
export default class ErrorBoundary extends React.Component {
  state = { error: null };

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    // Console is the only sink in the SPA today; an error reporter can hook
    // here without touching every page.
    console.error("Unhandled UI error:", error, info?.componentStack);
  }

  render() {
    if (!this.state.error) return this.props.children;

    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center px-4">
        <div className="w-full max-w-md rounded-xl border border-gray-200 bg-white p-6 text-center shadow-sm">
          <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-red-50 text-red-600">
            <FiAlertTriangle className="h-5 w-5" />
          </div>
          <h1 className="mt-3 text-base font-bold text-gray-900">
            Something went wrong
          </h1>
          <p className="mt-1 text-sm text-gray-500">
            This page hit an unexpected error. Your data is safe.
          </p>
          <div className="mt-4 flex items-center justify-center gap-2">
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="rounded-full bg-neutral-900 px-4 py-1.5 text-xs font-semibold text-white transition hover:bg-black"
            >
              Reload page
            </button>
            <a
              href="/"
              className="rounded-full border border-gray-200 px-4 py-1.5 text-xs font-semibold text-gray-700 transition hover:bg-gray-50"
            >
              Go home
            </a>
          </div>
        </div>
      </div>
    );
  }
}
