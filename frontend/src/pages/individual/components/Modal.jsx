import AccessibleModal from "../../../components/ui/Modal";

export default function Modal({ isOpen, onClose, children, labelledBy, describedBy }) {
  return (
    <AccessibleModal
      open={isOpen}
      onClose={onClose}
      labelledBy={labelledBy}
      describedBy={describedBy}
      overlayClassName="bg-black/50"
      panelClassName="mx-4 max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-xl p-6 shadow-xl"
    >
      {children}
    </AccessibleModal>
  );
}
