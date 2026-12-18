import { useCallback, useEffect, useState } from "react";
import { FiCheckCircle, FiCopy, FiDownload, FiShield } from "react-icons/fi";
import { setAuthSession, verifyTokenWithServer } from "../../utils/auth";
import { useToast } from "../ui/ToastContext";
import { api } from "../../utils/apiClient";
import { apiErrorMessage } from "../../utils/apiErrors";

const inputCls =
  "block w-full rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-900 outline-none focus:border-blue-500 focus:bg-white focus:ring-2 focus:ring-blue-500/10";
const primaryBtn =
  "inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-600 text-white text-xs font-semibold rounded-full hover:bg-blue-700 disabled:opacity-50";
const secondaryBtn =
  "inline-flex items-center gap-1.5 px-3 py-1.5 border border-gray-200 bg-white text-gray-700 text-xs font-semibold rounded-full hover:bg-gray-50";

export default function MfaSettings() {
  const [status, setStatus] = useState(null);
  const [setupData, setSetupData] = useState(null);
  const [recoveryCodes, setRecoveryCodes] = useState([]);
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const { showToast } = useToast();

  const loadStatus = useCallback(async () => {
    try {
      setStatus(await api.get("/api/auth/mfa/status"));
    } catch {
      // Leave the row in its loading state; the rest of settings still works.
    }
  }, []);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  async function adoptToken(token) {
    if (!token) return;
    // Enabling/disabling bumps token_version, so the old access token is dead.
    setAuthSession(token);
    try {
      await verifyTokenWithServer({ forceRefresh: true });
    } catch {
      // local hints only; the next request re-syncs
    }
  }

  async function startSetup() {
    setBusy(true);
    setError(null);
    try {
      const data = await api.post("/api/auth/mfa/setup");
      setSetupData(data);
      setRecoveryCodes([]);
      setCode("");
    } catch (err) {
      setError(apiErrorMessage(err, "Could not start setup."));
    } finally {
      setBusy(false);
    }
  }

  async function confirmEnable(event) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const data = await api.post("/api/auth/mfa/enable", { code });
      setRecoveryCodes(data.recovery_codes || []);
      setSetupData(null);
      setCode("");
      await adoptToken(data.access_token);
      await loadStatus();
      showToast({
        message: "Two-factor authentication enabled",
        type: "success",
        position: "side",
        duration: 3000,
      });
    } catch (err) {
      setError(apiErrorMessage(err, "Could not enable MFA."));
    } finally {
      setBusy(false);
    }
  }

  async function disable(event) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const data = await api.post("/api/auth/mfa/disable", { password, code });
      setPassword("");
      setCode("");
      setRecoveryCodes([]);
      await adoptToken(data.access_token);
      await loadStatus();
      showToast({
        message: "Two-factor authentication disabled",
        type: "warning",
        position: "side",
        duration: 3000,
      });
    } catch (err) {
      setError(apiErrorMessage(err, "Could not disable MFA."));
    } finally {
      setBusy(false);
    }
  }

  function copyCodes() {
    try {
      navigator.clipboard.writeText(recoveryCodes.join("\n"));
      showToast({ message: "Recovery codes copied", type: "success", position: "side" });
    } catch {
      // clipboard may be unavailable; the codes are still on screen
    }
  }

  function downloadCodes() {
    const blob = new Blob([recoveryCodes.join("\n") + "\n"], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "recruai-recovery-codes.txt";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  if (!status) {
    return (
      <div className="py-3">
        <p className="text-[13px] font-semibold text-gray-900">Two-factor authentication</p>
        <p className="text-xs text-gray-500 mt-0.5">Checking status…</p>
      </div>
    );
  }

  return (
    <div className="py-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[13px] font-semibold text-gray-900 flex items-center gap-1.5">
            <FiShield className="w-3.5 h-3.5 text-gray-500" />
            Two-factor authentication
            {status.enabled && (
              <span className="inline-flex items-center gap-1 text-[10px] font-bold uppercase tracking-wide text-green-700 bg-green-50 border border-green-200 rounded-full px-2 py-0.5">
                <FiCheckCircle className="w-3 h-3" /> On
              </span>
            )}
          </p>
          <p className="text-xs text-gray-500 mt-0.5 leading-snug">
            {status.enabled
              ? `An authenticator code is required at sign-in. ${status.recovery_codes_left} recovery codes left.`
              : "Add an authenticator app as a second step at sign-in."}
          </p>
        </div>
        {!status.enabled && !setupData && (
          <button type="button" onClick={startSetup} disabled={busy} className={primaryBtn}>
            Enable
          </button>
        )}
      </div>

      {error && (
        <p className="mt-2 text-[11.5px] font-medium text-red-700">{error}</p>
      )}

      {setupData && (
        <form onSubmit={confirmEnable} className="mt-3 rounded-lg border border-gray-200 bg-gray-50 p-3 space-y-2.5">
          <p className="text-xs text-gray-600 leading-relaxed">
            Add this key to your authenticator app (Google Authenticator,
            1Password, Authy…), then enter the 6-digit code it shows.
          </p>
          <code className="block break-all rounded-md border border-gray-200 bg-white px-2.5 py-2 text-[12px] font-mono text-gray-800">
            {setupData.secret}
          </code>
          <label className={labelCls} htmlFor="mfa-enable-code">
            Authenticator code
          </label>
          <input
            id="mfa-enable-code"
            className={inputCls}
            value={code}
            onChange={(e) => setCode(e.target.value)}
            inputMode="numeric"
            autoComplete="one-time-code"
            placeholder="123456"
            required
          />
          <div className="flex gap-2">
            <button type="submit" disabled={busy} className={primaryBtn}>
              {busy ? "Confirming…" : "Confirm and enable"}
            </button>
            <button
              type="button"
              onClick={() => { setSetupData(null); setError(null); }}
              className={secondaryBtn}
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {recoveryCodes.length > 0 && (
        <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3">
          <p className="text-xs font-semibold text-amber-900">
            Save these recovery codes now — they are shown once.
          </p>
          <div className="mt-2 grid grid-cols-2 gap-1 font-mono text-[12px] text-amber-900">
            {recoveryCodes.map((recoveryCode) => (
              <span key={recoveryCode}>{recoveryCode}</span>
            ))}
          </div>
          <div className="mt-2 flex gap-2">
            <button type="button" onClick={copyCodes} className={secondaryBtn}>
              <FiCopy className="w-3.5 h-3.5" /> Copy
            </button>
            <button type="button" onClick={downloadCodes} className={secondaryBtn}>
              <FiDownload className="w-3.5 h-3.5" /> Download
            </button>
          </div>
        </div>
      )}

      {status.enabled && (
        <form onSubmit={disable} className="mt-3 rounded-lg border border-gray-200 bg-gray-50 p-3 space-y-2.5">
          <p className="text-xs text-gray-600">
            Turn it off: confirm your password and a current code (or a
            recovery code).
          </p>
          <input
            className={inputCls}
            type="password"
            autoComplete="current-password"
            placeholder="Current password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          <input
            className={inputCls}
            value={code}
            onChange={(e) => setCode(e.target.value)}
            inputMode="numeric"
            autoComplete="one-time-code"
            placeholder="Authenticator or recovery code"
            required
          />
          <button type="submit" disabled={busy} className={secondaryBtn}>
            {busy ? "Disabling…" : "Disable two-factor"}
          </button>
        </form>
      )}
    </div>
  );
}

const labelCls = "block text-[10px] font-bold uppercase tracking-wider text-gray-500";
