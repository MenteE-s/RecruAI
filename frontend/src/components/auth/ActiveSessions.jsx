import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { FiLogOut, FiMonitor, FiSmartphone } from "react-icons/fi";
import { clearLocalAuth } from "../../utils/auth";
import { api } from "../../utils/apiClient";
import { apiErrorMessage } from "../../utils/apiErrors";
import { useToast } from "../ui/ToastContext";

function describeAgent(ua) {
  if (!ua) return "Unknown device";
  let browser = "Browser";
  if (/Edg\//.test(ua)) browser = "Edge";
  else if (/OPR\//.test(ua)) browser = "Opera";
  else if (/Chrome\//.test(ua)) browser = "Chrome";
  else if (/Firefox\//.test(ua)) browser = "Firefox";
  else if (/Safari\//.test(ua)) browser = "Safari";
  let os = "";
  if (/Windows/.test(ua)) os = "Windows";
  else if (/Mac OS X/.test(ua)) os = "macOS";
  else if (/Android/.test(ua)) os = "Android";
  else if (/iPhone|iPad/.test(ua)) os = "iOS";
  else if (/Linux/.test(ua)) os = "Linux";
  return `${browser}${os ? ` on ${os}` : ""}`;
}

function when(value) {
  if (!value) return "never";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "unknown" : date.toLocaleString();
}

export default function ActiveSessions() {
  const [sessions, setSessions] = useState(null);
  const [busyId, setBusyId] = useState(null);
  const navigate = useNavigate();
  const { showToast } = useToast();

  const load = useCallback(async () => {
    try {
      const data = await api.get("/api/auth/sessions");
      setSessions(data.sessions || []);
    } catch {
      setSessions([]);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function revoke(session) {
    if (!window.confirm("Sign this device out?")) return;
    setBusyId(session.id);
    try {
      await api.del(`/api/auth/sessions/${encodeURIComponent(session.id)}`);
      if (session.current) {
        clearLocalAuth();
        navigate("/signin", { replace: true });
        return;
      }
      showToast({
        message: "Device signed out",
        type: "success",
        position: "side",
      });
      await load();
    } catch (err) {
      showToast({
        message: apiErrorMessage(err, "Could not sign that device out."),
        type: "error",
        position: "side",
      });
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="py-3">
      <p className="text-[13px] font-semibold text-gray-900">Active sessions</p>
      <p className="text-xs text-gray-500 mt-0.5">
        Every browser or device signed in to your account.
      </p>
      {sessions === null ? (
        <p className="text-xs text-gray-400 mt-2">Loading…</p>
      ) : sessions.length === 0 ? (
        <p className="text-xs text-gray-400 mt-2">No other sessions.</p>
      ) : (
        <ul className="mt-2 divide-y divide-gray-100 rounded-lg border border-gray-200">
          {sessions.map((session) => {
            const Icon = /mobile|android|iphone|ipad/i.test(session.user_agent || "")
              ? FiSmartphone
              : FiMonitor;
            return (
              <li
                key={session.id}
                className="flex items-center justify-between gap-3 px-3 py-2"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <Icon className="w-4 h-4 text-gray-400 shrink-0" />
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-gray-900 truncate">
                      {describeAgent(session.user_agent)}
                      {session.current && (
                        <span className="ml-1.5 text-[10px] font-bold uppercase text-blue-700">
                          this device
                        </span>
                      )}
                    </p>
                    <p className="text-[11px] text-gray-400 truncate">
                      {session.ip_address || "unknown IP"} · last used{" "}
                      {when(session.last_used_at)}
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => revoke(session)}
                  disabled={busyId === session.id}
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-gray-500 hover:text-red-600 disabled:opacity-50 shrink-0"
                >
                  <FiLogOut className="w-3.5 h-3.5" />
                  Sign out
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
