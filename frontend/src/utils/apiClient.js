/**
 * One place for API calls: base URL, credentials, auth headers, error shape.
 *
 * Built on utils/auth.js, which keeps the access token in memory and handles
 * single-flight refresh on 401. New code should call this instead of fetch()
 * directly; the remaining ad-hoc call sites are migrated incrementally.
 */
import { getAuthHeaders, getBackendUrl } from "./auth";

export class ApiError extends Error {
  constructor(message, { status = 0, code, payload } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.payload = payload;
  }
}

async function request(path, { method = "GET", body, headers, signal, raw } = {}) {
  const url = /^https?:\/\//.test(path) ? path : `${getBackendUrl()}${path}`;
  const init = {
    method,
    credentials: "include",
    headers: { ...getAuthHeaders(headers) },
    signal,
  };
  if (body !== undefined) {
    if (typeof FormData !== "undefined" && body instanceof FormData) {
      // Let the browser set the multipart boundary.
      init.body = body;
    } else {
      init.headers["Content-Type"] = "application/json";
      init.body = typeof body === "string" ? body : JSON.stringify(body);
    }
  }

  let response;
  try {
    response = await fetch(url, init);
  } catch (err) {
    if (err && err.name === "AbortError") throw err;
    throw new ApiError("Network error. Check your connection and try again.");
  }

  if (raw) return response;

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(data?.error || `Request failed (${response.status})`, {
      status: response.status,
      code: data?.code,
      payload: data,
    });
  }
  return data;
}

export const api = {
  request,
  get: (path, options) => request(path, { ...options, method: "GET" }),
  post: (path, body, options) =>
    request(path, { ...options, method: "POST", body }),
  put: (path, body, options) =>
    request(path, { ...options, method: "PUT", body }),
  patch: (path, body, options) =>
    request(path, { ...options, method: "PATCH", body }),
  del: (path, options) => request(path, { ...options, method: "DELETE" }),
};

export default api;
