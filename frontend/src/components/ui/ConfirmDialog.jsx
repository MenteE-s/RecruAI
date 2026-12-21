import { useId } from "react";
import Modal from "./Modal";

/**
 * Modal replacement for ``window.confirm``.
 *
 * The native dialog blocks the page, cannot be styled, and on some browsers is
 * not announced with the action's context. This one keeps the page visible,
 * names the dialog, describes the consequence and is fully keyboard driven
 * (the shared Modal handles focus, Escape and restore).
 */
export default function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  danger = false,
  busy = false,
  onConfirm,
  onCancel,
}) {
  const titleId = useId();
  const messageId = useId();

  return (
    <Modal
      open={open}
      onClose={onCancel}
      labelledBy={titleId}
      describedBy={messageId}
      overlayClassName="bg-black/50"
    >
      <h2 id={titleId} className="text-base font-semibold text-gray-900">
        {title}
      </h2>
      <p id={messageId} className="mt-1 text-sm text-gray-600">
        {message}
      </p>
      <div className="mt-5 flex justify-end gap-2">
        <button
          type="button"
          onClick={onCancel}
          disabled={busy}
          className="rounded-lg border border-gray-200 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-60"
        >
          {cancelLabel}
        </button>
        <button
          type="button"
          onClick={onConfirm}
          disabled={busy}
          aria-busy={busy}
          className={`rounded-lg px-4 py-2 text-sm font-medium text-white disabled:opacity-60 ${
            danger ? "bg-red-600 hover:bg-red-700" : "bg-blue-600 hover:bg-blue-700"
          }`}
        >
          {busy ? "Working…" : confirmLabel}
        </button>
      </div>
    </Modal>
  );
}
