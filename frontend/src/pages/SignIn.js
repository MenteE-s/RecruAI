import React, { useState, useEffect } from "react";
import { useNavigate, Link } from "react-router-dom";
import {
  FiArrowLeft,
  FiEye,
  FiEyeOff,
  FiCheck,
  FiZap,
  FiTarget,
  FiUsers,
} from "react-icons/fi";
import { useToast } from "../components/ui/ToastContext";
import FormError from "../components/ui/FormError";
import { getSafeNextPath, setAuthSession } from "../utils/auth";
import { api } from "../utils/apiClient";
import { apiErrorMessage } from "../utils/apiErrors";
import OtpVerify from "../components/auth/OtpVerify";
import GoogleSignInButton from "../components/auth/GoogleSignInButton";

const HIGHLIGHTS = [
  { icon: FiTarget, title: "AI-matched jobs", text: "Roles tailored to your skills, not keywords." },
  { icon: FiZap, title: "Unlimited mock interviews", text: "Practice with instant AI feedback." },
  { icon: FiUsers, title: "Pipeline automation", text: "Applied → hired, fully tracked." },
];

// Shared by the field aria-describedby wiring and the error summary itself.
const ERROR_ID = "signin-error";

export default function SignIn() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [otpEmail, setOtpEmail] = useState(null);
  const [mfaChallenge, setMfaChallenge] = useState(null);
  const [mfaCode, setMfaCode] = useState("");
  const [lockSeconds, setLockSeconds] = useState(0);
  const navigate = useNavigate();
  const { showToast } = useToast();
  const nextPath = getSafeNextPath();

  // Count the lockout down; the sign-in button stays disabled until it ends.
  useEffect(() => {
    if (lockSeconds <= 0) return undefined;
    const timer = setTimeout(
      () => setLockSeconds((seconds) => Math.max(0, seconds - 1)),
      1000
    );
    return () => clearTimeout(timer);
  }, [lockSeconds]);

  // Verify stored token with the server on mount. If valid, redirect to dashboard.
  useEffect(() => {
    let mounted = true;
    async function run() {
      try {
        const { verifyTokenWithServer } = await import("../utils/auth");
        if (!mounted) return;
        const user = await verifyTokenWithServer();
        if (user) {
          navigate(nextPath || "/feed", { replace: true });
        }
      } catch (e) {
        // ignore
      }
    }
    run();
    return () => {
      mounted = false;
    };
  }, [navigate, nextPath]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("reset") === "success") {
      showToast({
        message: "Password reset — sign in with your new password",
        type: "success",
        position: "side",
        duration: 4000,
      });
    }
    if (params.get("expired") === "1") {
      showToast({
        message: "Your session expired or was revoked — please sign in again",
        type: "warning",
        position: "side",
        duration: 5000,
      });
    }
  }, [showToast]);

  async function submit(e) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      // Do not send a client-side role - the server determines it.
      const data = await api.post("/api/auth/login", { email, password });
      if (data.mfa_required) {
        // Password was correct, but no session exists until the second factor.
        setMfaChallenge(data.challenge_token);
        return;
      }
      // Keep the access token in memory only; the refresh cookie is HttpOnly.
      setAuthSession(data.access_token, data.user);
      showToast({
        message: "Signed in",
        type: "success",
        position: "side",
        duration: 2200,
      });
      // prefer SPA navigation but fall back to full reload if SPA route doesn't take
      navigate(nextPath || "/feed", { replace: true });
      if (typeof window !== "undefined") {
        // small delay: if SPA navigation didn't change the path (protected route may redirect),
        // force a hard navigation to help surface errors in the network tab.
        setTimeout(() => {
          if (window.location.pathname === "/signin") {
            // eslint-disable-next-line no-console
            console.warn(
              "SPA navigation to /dashboard didn't take effect — forcing full reload"
            );
            window.location.assign(nextPath || "/feed");
          }
        }, 600);
      }
    } catch (err) {
      // Unverified account: move to the OTP step (a fresh code was sent).
      if (err.status === 403 && err.code === "email_not_verified") {
        const payload = err.payload || {};
        setOtpEmail(payload.email || email);
        showToast({
          message: payload.code_resent
            ? "Account not verified — we sent you a fresh code"
            : "Account not verified — enter your code or resend it",
          type: "warning",
          position: "side",
          duration: 4000,
        });
        return;
      }
      const msg = apiErrorMessage(err, "Sign in failed");
      if (err.status === 423) {
        const retry = Number(err.payload?.retry_after) || 0;
        if (retry > 0) setLockSeconds(retry);
      }
      setError(msg);
      showToast({
        message: msg,
        type: "error",
        position: "side",
        duration: 3500,
      });
    } finally {
      setLoading(false);
    }
  }

  async function submitMfa(e) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const data = await api.post("/api/auth/mfa/verify", {
        challenge_token: mfaChallenge,
        code: mfaCode.trim(),
      });
      setAuthSession(data.access_token, data.user);
      showToast({
        message: "Signed in",
        type: "success",
        position: "side",
        duration: 2200,
      });
      navigate(nextPath || "/feed", { replace: true });
    } catch (err) {
      setError(apiErrorMessage(err, "Verification failed"));
    } finally {
      setLoading(false);
    }
  }

  function handleVerified(data) {
    setAuthSession(data.access_token, data.user);
    showToast({ message: "Email verified — signed in", type: "success", position: "side", duration: 2400 });
    navigate(nextPath || "/feed", { replace: true });
  }

  return (
    <div className="min-h-screen bg-white text-neutral-900">
      <div className="grid min-h-screen grid-cols-1 lg:grid-cols-2">
        {/* Left — form column */}
        <div className="flex flex-col px-6 py-6 sm:px-12 lg:px-16 xl:px-24">
          <div className="flex items-center justify-between">
            <button
              onClick={() => navigate("/")}
              className="inline-flex items-center gap-1.5 text-sm font-medium text-neutral-500 hover:text-neutral-900 transition-colors"
              type="button"
            >
              <FiArrowLeft className="w-4 h-4" /> Back
            </button>
            <span className="text-sm font-extrabold tracking-tight">
              RecruAI <span className="font-medium text-neutral-400">by MenteE</span>
            </span>
          </div>

          <div className="flex flex-1 items-center justify-center py-10">
            <div className="w-full max-w-md">
              {mfaChallenge ? (
                <>
                  <p className="text-xs font-bold uppercase tracking-[0.2em] text-neutral-400">
                    Two-factor check
                  </p>
                  <h1 className="mt-2 text-3xl font-extrabold tracking-tight sm:text-4xl">
                    Confirm it&apos;s you
                  </h1>
                  <p className="mt-2 text-sm text-neutral-500">
                    Enter the 6-digit code from your authenticator app, or one
                    of your recovery codes.
                  </p>
                  <FormError id={ERROR_ID}>{error}</FormError>
                  <form onSubmit={submitMfa} className="mt-6 space-y-4">
                    <div>
                      <label
                        htmlFor="signin-mfa-code"
                        className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-neutral-500"
                      >
                        Code
                      </label>
                      <input
                        id="signin-mfa-code"
                        aria-invalid={error ? true : undefined}
                        aria-describedby={error ? ERROR_ID : undefined}
                        className="block w-full rounded-lg border border-gray-200 bg-gray-50 px-3.5 py-2.5 text-sm text-neutral-900 placeholder-gray-400 outline-none transition focus:border-neutral-900 focus:bg-white focus:ring-2 focus:ring-neutral-900/10"
                        value={mfaCode}
                        onChange={(e) => setMfaCode(e.target.value)}
                        type="text"
                        inputMode="numeric"
                        autoComplete="one-time-code"
                        placeholder="123456 or recovery code"
                        autoFocus
                        required
                      />
                    </div>
                    <button
                      className="w-full rounded-lg bg-neutral-900 py-3 text-sm font-bold text-white transition hover:bg-black disabled:cursor-not-allowed disabled:opacity-60"
                      disabled={loading}
                      type="submit"
                    >
                      {loading ? "Verifying…" : "Verify"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setMfaChallenge(null);
                        setMfaCode("");
                        setError(null);
                      }}
                      className="w-full text-center text-xs font-semibold text-neutral-500 underline underline-offset-4 hover:text-neutral-900"
                    >
                      Back to sign in
                    </button>
                  </form>
                </>
              ) : otpEmail ? (
                <OtpVerify email={otpEmail} onVerified={handleVerified} onBack={() => setOtpEmail(null)} />
              ) : (
              <>
              <p className="text-xs font-bold uppercase tracking-[0.2em] text-neutral-400">
                Welcome back
              </p>
              <h1 className="mt-2 text-3xl font-extrabold tracking-tight sm:text-4xl">
                Sign in to RecruAI
              </h1>
              <p className="mt-2 text-sm text-neutral-500">
                New here?{" "}
                <Link
                  to="/register"
                  className="font-semibold text-neutral-900 underline underline-offset-4 hover:no-underline"
                >
                  Create an account
                </Link>
              </p>

              <FormError id={ERROR_ID}>{error}</FormError>

              <form onSubmit={submit} className="mt-6 space-y-4">
                <div>
                  <label
                    htmlFor="signin-email"
                    className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-neutral-500"
                  >
                    Email
                  </label>
                  <input
                    id="signin-email"
                    aria-invalid={error ? true : undefined}
                    aria-describedby={error ? ERROR_ID : undefined}
                    className="block w-full rounded-lg border border-gray-200 bg-gray-50 px-3.5 py-2.5 text-sm text-neutral-900 placeholder-gray-400 outline-none transition focus:border-neutral-900 focus:bg-white focus:ring-2 focus:ring-neutral-900/10"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    type="email"
                    autoComplete="email"
                    placeholder="you@example.com"
                    required
                  />
                </div>
                <div>
                  <label
                    htmlFor="signin-password"
                    className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-neutral-500"
                  >
                    Password
                  </label>
                  <div className="relative">
                    <input
                      id="signin-password"
                      aria-invalid={error ? true : undefined}
                      aria-describedby={error ? ERROR_ID : undefined}
                      className="block w-full rounded-lg border border-gray-200 bg-gray-50 px-3.5 py-2.5 pr-11 text-sm text-neutral-900 placeholder-gray-400 outline-none transition focus:border-neutral-900 focus:bg-white focus:ring-2 focus:ring-neutral-900/10"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      type={showPassword ? "text" : "password"}
                      autoComplete="current-password"
                      placeholder="••••••••"
                      required
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((s) => !s)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-neutral-400 hover:text-neutral-900 transition-colors"
                      aria-label={showPassword ? "Hide password" : "Show password"}
                    >
                      {showPassword ? (
                        <FiEyeOff className="w-5 h-5" />
                      ) : (
                        <FiEye className="w-5 h-5" />
                      )}
                    </button>
                  </div>
                  <div className="mt-1.5 text-right">
                    <Link
                      to="/forgot-password"
                      className="text-xs font-semibold text-neutral-500 underline underline-offset-4 transition-colors hover:text-neutral-900"
                    >
                      Forgot password?
                    </Link>
                  </div>
                </div>
                <button
                  className="w-full rounded-lg bg-neutral-900 py-3 text-sm font-bold text-white transition hover:bg-black disabled:cursor-not-allowed disabled:opacity-60"
                  disabled={loading || lockSeconds > 0}
                  type="submit"
                >
                  {lockSeconds > 0
                    ? `Try again in ${Math.floor(lockSeconds / 60)}:${String(lockSeconds % 60).padStart(2, "0")}`
                    : loading
                    ? "Signing in…"
                    : "Sign in"}
                </button>
              </form>

              <GoogleSignInButton
                text="signin_with"
                onSuccess={() => navigate(nextPath || "/feed", { replace: true })}
              />

              <p className="mt-6 text-center text-xs leading-relaxed text-neutral-400">
                By continuing you agree to our{" "}
                <Link to="/terms" className="underline underline-offset-2 hover:text-neutral-700">
                  Terms
                </Link>{" "}
                and{" "}
                <Link to="/privacy" className="underline underline-offset-2 hover:text-neutral-700">
                  Privacy Policy
                </Link>
                .
              </p>
              </>
              )}
            </div>
          </div>
        </div>

        {/* Right — brand panel */}
        <div className="relative hidden overflow-hidden bg-neutral-900 text-white lg:flex lg:flex-col lg:justify-between lg:p-12 xl:p-16">
          <div
            className="pointer-events-none absolute inset-0 opacity-[0.35]"
            style={{
              backgroundImage:
                "radial-gradient(circle at 80% 10%, rgba(255,255,255,0.14), transparent 45%), radial-gradient(circle at 10% 90%, rgba(255,255,255,0.08), transparent 40%)",
            }}
          />
          <div className="relative">
            <span className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs font-semibold text-neutral-200">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              Live — AI hiring platform
            </span>
            <h2 className="mt-6 text-4xl font-extrabold leading-[1.05] tracking-tight xl:text-5xl">
              Welcome back.
              <br />
              <span className="text-neutral-400">Pick up where you left off.</span>
            </h2>
          </div>

          <div className="relative space-y-5">
            {HIGHLIGHTS.map(({ icon: Icon, title, text }) => (
              <div key={title} className="flex items-start gap-4">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-white/10 bg-white/[0.06]">
                  <Icon className="h-5 w-5 text-emerald-400" />
                </div>
                <div>
                  <p className="text-sm font-bold">{title}</p>
                  <p className="mt-0.5 text-sm text-neutral-400">{text}</p>
                </div>
              </div>
            ))}
            <div className="flex items-center gap-2 border-t border-white/10 pt-6 text-xs text-neutral-400">
              <FiCheck className="h-4 w-4 text-emerald-400" />
              Built for Pakistan — expanding across the Gulf &amp; beyond
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
