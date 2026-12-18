import { ApiError } from "../utils/apiClient";
import { apiErrorMessage } from "../utils/apiErrors";

test("server messages win over the status default", () => {
  const error = new ApiError("invalid credentials", { status: 401 });

  expect(apiErrorMessage(error)).toBe("invalid credentials");
});

test("known codes get consistent wording", () => {
  const error = new ApiError("raw text", {
    status: 401,
    code: "mfa_step_up_required",
  });

  expect(apiErrorMessage(error)).toBe("Confirm your second factor to continue.");
});

test("bare statuses fall back to a human message", () => {
  expect(apiErrorMessage(new ApiError("", { status: 429 }))).toBe(
    "Too many requests. Wait a moment and try again."
  );
  expect(apiErrorMessage(new ApiError("", { status: 0 }))).toMatch(/Network error/);
});

test("missing errors use the caller fallback", () => {
  expect(apiErrorMessage(null, "Could not save.")).toBe("Could not save.");
});
