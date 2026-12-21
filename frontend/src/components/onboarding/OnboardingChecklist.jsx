import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { FiArrowRight, FiCheck, FiCircle, FiX } from "react-icons/fi";
import { api } from "../../utils/apiClient";

const DISMISS_KEY = "recruai-onboarding-dismissed";

/**
 * First-run checklist for individual accounts.
 *
 * Progress is server-computed from real rows, so the card cannot claim work
 * that did not happen. It hides itself once every step is done, and a
 * dismissal is remembered locally.
 */
export default function OnboardingChecklist({ className = "" }) {
  const [progress, setProgress] = useState(null);
  const [dismissed, setDismissed] = useState(
    () => typeof window !== "undefined" && localStorage.getItem(DISMISS_KEY) === "1"
  );

  useEffect(() => {
    let cancelled = false;
    api
      .get("/api/onboarding/progress")
      .then((data) => {
        if (!cancelled) setProgress(data);
      })
      .catch(() => {
        // A checklist is optional chrome; never break the dashboard for it.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (dismissed || !progress || progress.all_done) return null;

  const { steps, completed, total, next_step: nextStep } = progress;
  const percent = total ? Math.round((completed / total) * 100) : 0;

  const dismiss = () => {
    localStorage.setItem(DISMISS_KEY, "1");
    setDismissed(true);
  };

  return (
    <section
      aria-labelledby="onboarding-title"
      className={`bg-white border border-gray-200 rounded-xl shadow-sm ${className}`}
    >
      <div className="flex items-start justify-between gap-2 border-b border-gray-100 px-4 py-3">
        <div className="min-w-0">
          <h2 id="onboarding-title" className="text-sm font-bold text-gray-900">
            Get set up
          </h2>
          <p className="text-[11px] text-gray-500 truncate">
            {completed} of {total} done
            {nextStep ? ` · next: ${nextStep.label}` : ""}
          </p>
        </div>
        <button
          type="button"
          onClick={dismiss}
          aria-label="Dismiss setup checklist"
          className="p-1 text-gray-400 hover:text-gray-700"
        >
          <FiX className="w-4 h-4" />
        </button>
      </div>
      <div className="px-4 pt-3">
        <div
          className="h-1.5 rounded bg-gray-100"
          role="progressbar"
          aria-label="Setup progress"
          aria-valuenow={percent}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <div className="h-1.5 rounded bg-blue-600" style={{ width: `${percent}%` }} />
        </div>
      </div>
      <ul className="px-2 py-2">
        {steps.map((step) => (
          <li key={step.id}>
            <Link
              to={step.to}
              className="flex items-center gap-2 rounded-lg px-2 py-1.5 text-xs hover:bg-gray-50"
            >
              {step.done ? (
                <FiCheck aria-hidden className="w-3.5 h-3.5 text-green-600" />
              ) : (
                <FiCircle aria-hidden className="w-3.5 h-3.5 text-gray-300" />
              )}
              <span className={step.done ? "text-gray-400 line-through" : "text-gray-700"}>
                {step.label}
              </span>
              {step.done ? (
                <span className="sr-only">(done)</span>
              ) : (
                <FiArrowRight aria-hidden className="ml-auto w-3 h-3 text-gray-300" />
              )}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
