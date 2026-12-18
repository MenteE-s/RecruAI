import React from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import MfaSettings from "../components/auth/MfaSettings";
import { ToastProvider } from "../components/ui/ToastContext";

const renderWithToast = (ui) => render(<ToastProvider>{ui}</ToastProvider>);

afterEach(() => {
  jest.restoreAllMocks();
});

test("shows the enable action when MFA is off", async () => {
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    json: async () => ({ enabled: false, recovery_codes_left: 0 }),
  });

  renderWithToast(<MfaSettings />);

  expect(
    await screen.findByRole("button", { name: /enable/i })
  ).toBeInTheDocument();
});

test("enable flow shows the secret and then the recovery codes", async () => {
  let enabled = false;
  global.fetch = jest.fn(async (url) => {
    if (url.includes("/mfa/status")) {
      return {
        ok: true,
        json: async () => ({
          enabled,
          recovery_codes_left: enabled ? 1 : 0,
        }),
      };
    }
    if (url.includes("/mfa/setup")) {
      return {
        ok: true,
        json: async () => ({
          secret: "JBSWY3DPEHPK3PXP",
          otpauth_url: "otpauth://totp/RecruAI:x",
        }),
      };
    }
    if (url.includes("/mfa/enable")) {
      enabled = true;
      return {
        ok: true,
        json: async () => ({
          recovery_codes: ["aaaa-bbbb-cccc"],
          access_token: "new-access-token",
        }),
      };
    }
    if (url.includes("/auth/me")) {
      return { ok: false, status: 401, json: async () => ({}) };
    }
    return { ok: false, status: 404, json: async () => ({}) };
  });

  renderWithToast(<MfaSettings />);

  await userEvent.click(await screen.findByRole("button", { name: /enable/i }));
  expect(await screen.findByText("JBSWY3DPEHPK3PXP")).toBeInTheDocument();

  await userEvent.type(screen.getByLabelText(/authenticator code/i), "123456");
  await userEvent.click(screen.getByRole("button", { name: /confirm and enable/i }));

  expect(await screen.findByText("aaaa-bbbb-cccc")).toBeInTheDocument();
  expect(
    screen.getByText(/save these recovery codes now/i)
  ).toBeInTheDocument();
});

test("shows the disable form when MFA is on", async () => {
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    json: async () => ({ enabled: true, recovery_codes_left: 7 }),
  });

  renderWithToast(<MfaSettings />);

  expect(await screen.findByText(/recovery codes left/i)).toBeInTheDocument();
  expect(
    screen.getByRole("button", { name: /disable two-factor/i })
  ).toBeInTheDocument();
});
