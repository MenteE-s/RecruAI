import { useCallback, useEffect, useState } from "react";
import { FiLink } from "react-icons/fi";
import { getAuthHeaders, getBackendUrl } from "../../utils/auth";
import { useToast } from "../ui/ToastContext";
import GoogleSignInButton from "./GoogleSignInButton";

/**
 * "Connected accounts" block for Settings → Security.
 *
 * Lists the external identities linked to the account and lets the user
 * connect/disconnect Google. The backend refuses to remove the last way in
 * (no password and no other identity), so the UI only explains it.
 */
export default function ConnectedAccounts() {
  const [state, setState] = useState({
    loading: true,
    identities: [],
    hasPassword: true,
  });
  const [busy, setBusy] = useState(false);
  const { showToast } = useToast();

  const load = useCallback(async () => {
    try {
      const res = await fetch(`${getBackendUrl()}/api/auth/identities`, {
        credentials: "include",
        headers: getAuthHeaders(),
      });
      if (!res.ok) throw new Error();
      const data = await res.json();
      setState({
        loading: false,
        identities: data.identities || [],
        hasPassword: Boolean(data.has_password),
      });
    } catch {
      setState((s) => ({ ...s, loading: false }));
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const google = state.identities.find((i) => i.provider === "google");

  async function disconnect() {
    setBusy(true);
    try {
      const res = await fetch(`${getBackendUrl()}/api/auth/identities/google`, {
        method: "DELETE",
        credentials: "include",
        headers: getAuthHeaders(),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showToast({
          message: data.error || "Could not disconnect Google",
          type: "error",
          position: "side",
          duration: 4000,
        });
        return;
      }
      showToast({
        message: "Google disconnected",
        type: "success",
        position: "side",
        duration: 2200,
      });
      await load();
    } finally {
      setBusy(false);
    }
  }

  if (state.loading) return null;

  return (
    <div className="py-3">
      <p className="text-[13px] font-semibold text-gray-900">Connected accounts</p>
      <p className="text-xs text-gray-500 mt-0.5 leading-relaxed">
        Sign in with Google in one tap. Your password keeps working either way.
      </p>

      <div className="mt-2.5 flex items-center justify-between gap-3 rounded-lg border border-gray-200 px-3 py-2.5">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-7 h-7 bg-gray-50 border border-gray-200 rounded-md flex items-center justify-center shrink-0">
            <FiLink className="w-3.5 h-3.5 text-gray-500" />
          </div>
          <div className="min-w-0">
            <p className="text-[13px] font-semibold text-gray-900 leading-tight">Google</p>
            <p className="text-xs text-gray-500 mt-0.5 truncate">
              {google ? `Connected as ${google.email}` : "Not connected"}
            </p>
          </div>
        </div>
        {google && (
          <button
            type="button"
            onClick={disconnect}
            disabled={busy}
            className="px-3 py-1 border border-gray-200 bg-white text-gray-700 text-xs font-semibold hover:bg-gray-50 rounded-full shrink-0 transition-colors disabled:opacity-50"
          >
            Disconnect
          </button>
        )}
      </div>

      {!google && (
        <GoogleSignInButton
          endpoint="/api/auth/google/link"
          text="continue_with"
          showDivider={false}
          successMessage="Google connected"
          onSuccess={load}
        />
      )}

      {google && !state.hasPassword && (
        <p className="mt-2 text-[11px] text-gray-500">
          Google is your only sign-in method. Set a password before disconnecting.
        </p>
      )}
    </div>
  );
}
