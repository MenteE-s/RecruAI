import { useId } from "react";
import Modal from "./Modal";

const inputCls =
  "w-full p-2 bg-white border border-gray-300 rounded text-gray-900 placeholder-gray-400 focus:ring-2 focus:ring-blue-500";

export default function PersonalInfoModal({ isOpen, onClose, data, onSave, saving }) {
  const titleId = useId();

  return (
    <Modal isOpen={isOpen} onClose={onClose} labelledBy={titleId}>
      <h2 id={titleId} className="text-xl font-bold text-gray-900 mb-4">Edit Personal Information</h2>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const formData = new FormData(e.target);
          onSave({
            name: formData.get("name"),
            headline: formData.get("headline"),
            email: formData.get("email"),
            phone: formData.get("phone"),
            location: formData.get("location"),
            website: formData.get("website"),
            linkedin: formData.get("linkedin"),
          });
        }}>
        <div className="space-y-4">
          <div>
            <label htmlFor="personal-name" className="block text-sm font-medium text-gray-700 mb-1">Full Name *</label>
            <input id="personal-name" type="text" name="name" defaultValue={data?.name || ""} className={inputCls} required />
          </div>
          <div>
            <label htmlFor="personal-headline" className="block text-sm font-medium text-gray-700 mb-1">Headline</label>
            <input id="personal-headline" type="text" name="headline" defaultValue={data?.headline || ""} placeholder="e.g. Web Developer, Software Engineer" className={inputCls} />
          </div>
          <div>
            <label htmlFor="personal-email" className="block text-sm font-medium text-gray-700 mb-1">Email Address *</label>
            <input id="personal-email" type="email" name="email" defaultValue={data?.email || ""} className={inputCls} required />
          </div>
          <div>
            <label htmlFor="personal-phone" className="block text-sm font-medium text-gray-700 mb-1">Phone Number</label>
            <input id="personal-phone" type="tel" name="phone" defaultValue={data?.phone || ""} className={inputCls} />
          </div>
          <div>
            <label htmlFor="personal-location" className="block text-sm font-medium text-gray-700 mb-1">Location</label>
            <input id="personal-location" type="text" name="location" defaultValue={data?.location || ""} className={inputCls} />
          </div>
          <div>
            <label htmlFor="personal-website" className="block text-sm font-medium text-gray-700 mb-1">Personal Website</label>
            <input id="personal-website" type="url" name="website" defaultValue={data?.website || ""} className={inputCls} />
          </div>
          <div>
            <label htmlFor="personal-linkedin" className="block text-sm font-medium text-gray-700 mb-1">LinkedIn Profile</label>
            <input id="personal-linkedin" type="url" name="linkedin" defaultValue={data?.linkedin || ""} className={inputCls} />
          </div>
        </div>
        <div className="flex gap-3 justify-end mt-6">
          <button type="button" onClick={onClose} className="px-4 py-2 border border-gray-300 rounded-lg text-gray-700 hover:bg-gray-50">Cancel</button>
          <button type="submit" disabled={saving} aria-busy={saving} className="px-4 py-2 bg-blue-700 text-white rounded-lg hover:bg-blue-800 disabled:opacity-50 disabled:cursor-not-allowed">
            {saving ? (
              <>
                <span className="sr-only">Saving</span>
                <div aria-hidden className="animate-spin rounded-full h-4 w-4 border-b-2 border-white"></div>
              </>
            ) : "Update"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
