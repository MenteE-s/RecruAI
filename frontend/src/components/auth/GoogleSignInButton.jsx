import React, { useEffect, useRef, useState } from "react";
import { getBackendUrl, setAuthSession } from "../../utils/auth";
import { useToast } from "../ui/ToastContext";

const GIS_SRC = "https://accounts.google.com/gsi/client";

/** Load the Google Identity Services script once. */
function loadGis() {
  if (typeof window === "undefined") return Promise.reject(new Error("no window"));
  if (window.google?.accounts?.id) return Promise.resolve(window.google);
  if (!window.__gisPromise) {
    window.__gisPromise = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = GIS_SRC;
      script.async = true;
      script.defer = true;
      script.onload = () => resolve(window.google);
      script.onerror = () => reject(new Error("Could not load Google sign-in"));
      document.body.appendChild(script);
    });
  }
  return window.__gisPromise;
}

/**
 * "Continue with Google" using Google Identity Services.
 *
 * The Google ID token is verified by the backend (/api/auth/google), which
 * then issues the same session as a password login. Hidden entirely unless
 * REACT_APP_GOOGLE_CLIENT_ID is configured.
 */
export default function GoogleSignInButton({
  onSuccess,
  text = "continue_with",
  endpoint = "/api/auth/google",
  showDivider = true,
  successMessage = "Signed in with Google",
}) {
  const containerRef = useRef(null);
  const [busy, setBusy] = useState(false);
  const { showToast } = useToast();
  const clientId = process.env.REACT_APP_GOOGLE_CLIENT_ID;

  useEffect(() => {
    let cancelled = false;
    if (!clientId || !containerRef.current) return undefined;

    async function handleCredential(response) {
      if (!response?.credential) return;
      setBusy(true);
      try {
        const res = await fetch(`${getBackendUrl()}${endpoint}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify({ credential: response.credential }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          showToast({
            message: data.error || "Google sign-in failed",
            type: "error",
            position: "side",
            duration: 4000,
          });
          return;
        }
        // Login returns tokens; the link endpoint returns only a message.
        if (data.access_token) setAuthSession(data.access_token, data.user);
        showToast({
          message: successMessage,
          type: "success",
          position: "side",
          duration: 2200,
        });
        if (onSuccess) onSuccess(data);
      } catch {
        showToast({
          message: "Network error during Google sign-in",
          type: "error",
          position: "side",
          duration: 3500,
        });
      } finally {
        setBusy(false);
      }
    }

    loadGis()
      .then((google) => {
        if (cancelled || !containerRef.current) return;
        google.accounts.id.initialize({
          client_id: clientId,
          callback: handleCredential,
          ux_mode: "popup",
        });
        google.accounts.id.renderButton(containerRef.current, {
          type: "standard",
          theme: document.documentElement.classList.contains("dark")
            ? "filled_black"
            : "outline",
          size: "large",
          shape: "pill",
          text,
          logo_alignment: "left",
          width: Math.min(containerRef.current.offsetWidth || 320, 400),
        });
      })
      .catch(() => {
        /* script blocked or offline: the button simply does not render */
      });

    return () => {
      cancelled = true;
    };
    // handleCredential closes over current props/toast; re-render only when
    // the client id or button text changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clientId, text]);

  if (!clientId) return null;

  return (
    <div className="mt-6">
      {showDivider && (
        <div className="flex items-center gap-3">
          <div className="h-px flex-1 bg-line" />
          <span className="text-[11px] font-semibold uppercase tracking-wider text-gray-500">
            or
          </span>
          <div className="h-px flex-1 bg-line" />
        </div>
      )}
      <div
        ref={containerRef}
        className={`mt-4 flex justify-center ${busy ? "pointer-events-none opacity-60" : ""}`}
        aria-busy={busy}
      />
    </div>
  );
}
