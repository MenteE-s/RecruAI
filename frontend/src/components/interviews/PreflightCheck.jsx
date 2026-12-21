import { useEffect, useState } from "react";
import { FiCamera, FiCheckCircle, FiMic, FiVideoOff } from "react-icons/fi";

const UNSUPPORTED = "This browser cannot access your camera or microphone.";
const DENIED =
  "Camera or microphone access was blocked. Allow it in the browser's site settings, then try again.";
const NO_DEVICE = "No camera or microphone was found. You can still join to listen and type.";

/**
 * Mic/camera check before joining a video call.
 *
 * Devices are enumerated on mount (labels are empty until permission is
 * granted), and permission is only requested when the user clicks test - the
 * room itself asks on join. A denial is a named state with a clear message,
 * never a silent failure.
 */
export default function PreflightCheck({ className = "" }) {
  const [status, setStatus] = useState("idle"); // idle | testing | ready | denied | unsupported
  const [devices, setDevices] = useState({ cameras: 0, microphones: 0 });

  useEffect(() => {
    let cancelled = false;
    if (!navigator?.mediaDevices?.enumerateDevices) {
      setStatus("unsupported");
      return undefined;
    }
    navigator.mediaDevices
      .enumerateDevices()
      .then((list) => {
        if (cancelled) return;
        setDevices({
          cameras: list.filter((d) => d.kind === "videoinput").length,
          microphones: list.filter((d) => d.kind === "audioinput").length,
        });
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  async function testDevices() {
    if (!navigator?.mediaDevices?.getUserMedia) {
      setStatus("unsupported");
      return;
    }
    setStatus("testing");
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
        video: true,
      });
      setStatus("ready");
    } catch (error) {
      // NotAllowedError is the permission denial; anything else (no device,
      // busy camera) gets its own message rather than a generic failure.
      setStatus(error?.name === "NotAllowedError" ? "denied" : "error");
    } finally {
      // Release the devices immediately: the room opens its own stream.
      stream?.getTracks?.().forEach((track) => track.stop());
    }
  }

  const message =
    status === "denied"
      ? DENIED
      : status === "unsupported"
      ? UNSUPPORTED
      : status === "error"
      ? NO_DEVICE
      : null;

  return (
    <div className={`border border-gray-200 bg-gray-50 p-3 ${className}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3 text-sm text-gray-700">
          <span className="inline-flex items-center gap-1.5">
            <FiCamera aria-hidden className="h-4 w-4 text-gray-400" />
            {devices.cameras || "No"} camera{devices.cameras === 1 ? "" : "s"}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <FiMic aria-hidden className="h-4 w-4 text-gray-400" />
            {devices.microphones || "No"} mic{devices.microphones === 1 ? "" : "s"}
          </span>
        </div>
        <button
          type="button"
          onClick={testDevices}
          disabled={status === "testing" || status === "unsupported"}
          className="inline-flex items-center gap-1.5 border border-gray-300 bg-white px-3 py-1.5 text-xs font-medium text-gray-700 hover:bg-gray-100 disabled:opacity-60"
        >
          {status === "ready" ? (
            <>
              <FiCheckCircle aria-hidden className="h-3.5 w-3.5 text-green-600" />
              Camera & mic work
            </>
          ) : (
            <>
              {status === "testing" ? (
                <span aria-hidden className="h-3.5 w-3.5 animate-spin rounded-full border-b-2 border-gray-500" />
              ) : (
                <FiVideoOff aria-hidden className="h-3.5 w-3.5" />
              )}
              {status === "testing" ? "Checking…" : "Test camera & mic"}
            </>
          )}
        </button>
      </div>
      {message ? (
        <p role="alert" className="mt-2 text-xs text-amber-700">
          {message}
        </p>
      ) : null}
    </div>
  );
}
