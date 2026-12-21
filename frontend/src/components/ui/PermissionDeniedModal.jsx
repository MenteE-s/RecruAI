import { useId } from "react";
import { FiLock } from "react-icons/fi";
import Modal from "./Modal";

export default function PermissionDeniedModal({ open, title = "Access denied", message, onClose }) {
  const titleId = useId();
  const messageId = useId();
  return (
    <Modal
      open={open}
      onClose={onClose}
      labelledBy={titleId}
      describedBy={messageId}
      overlayClassName="bg-gray-900/60"
    >
      <div className="mb-3 flex items-center gap-2">
        <FiLock aria-hidden className="h-5 w-5 text-amber-600" />
        <h2 id={titleId} className="text-base font-semibold text-gray-900">{title}</h2>
      </div>
      <p id={messageId} className="text-sm text-gray-600">
        {message || "You do not have permission to view this page. If you believe this is a mistake, contact support."}
      </p>
      <div className="mt-5 flex justify-end gap-2">
        <button
          type="button"
          onClick={onClose}
          className="rounded border border-gray-200 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
        >
          Close
        </button>
      </div>
    </Modal>
  );
}
