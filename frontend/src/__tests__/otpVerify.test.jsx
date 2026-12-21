/** Shared OTP step: six digits, paste, auto-verify, resend cooldown. */
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import OtpVerify from "../components/auth/OtpVerify";
import { api } from "../utils/apiClient";

jest.mock("../utils/apiClient", () => ({ api: { post: jest.fn() } }));

beforeEach(() => {
  api.post.mockReset();
});

function setupOtp(onVerified = jest.fn()) {
  render(<OtpVerify email="candidate@example.com" onVerified={onVerified} />);
  return onVerified;
}

test("six labelled digit boxes are rendered", () => {
  setupOtp();

  expect(screen.getByRole("group", { name: "Verification code" })).toBeInTheDocument();
  expect(screen.getAllByLabelText(/Digit \d/)).toHaveLength(6);
});

test("pasting the full code verifies it", async () => {
  api.post.mockResolvedValue({ access_token: "t", user: { id: 1 } });
  const handleVerified = setupOtp();

  fireEvent.paste(screen.getByLabelText("Digit 1"), {
    clipboardData: { getData: () => "123456" },
  });

  await waitFor(() =>
    expect(api.post).toHaveBeenCalledWith("/api/auth/otp/verify", {
      email: "candidate@example.com",
      code: "123456",
    })
  );
  await waitFor(() =>
    expect(handleVerified).toHaveBeenCalledWith({ access_token: "t", user: { id: 1 } })
  );
});

test("a rejected code is announced and the boxes describe it", async () => {
  api.post.mockRejectedValue({ message: "That code is not valid." });
  setupOtp();

  fireEvent.paste(screen.getByLabelText("Digit 1"), {
    clipboardData: { getData: () => "000000" },
  });

  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("That code is not valid.");
  expect(screen.getByLabelText("Digit 1")).toHaveAttribute("aria-invalid", "true");
  expect(screen.getByRole("group")).toHaveAttribute("aria-describedby", "otp-error");
});

test("resend requests a fresh code and starts the cooldown", async () => {
  api.post.mockResolvedValue({});
  setupOtp();

  userEvent.click(screen.getByRole("button", { name: /Resend code/ }));

  await waitFor(() =>
    expect(api.post).toHaveBeenCalledWith("/api/auth/otp/request", {
      email: "candidate@example.com",
    })
  );
  expect(await screen.findByRole("button", { name: /Resend in 60s/ })).toBeDisabled();
});
