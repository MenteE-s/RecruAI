import React from "react";
import { render, screen } from "@testing-library/react";
import ConnectedAccounts from "../components/auth/ConnectedAccounts";
import { ToastProvider } from "../components/ui/ToastContext";

const renderWithToast = (ui) => render(<ToastProvider>{ui}</ToastProvider>);

afterEach(() => {
  jest.restoreAllMocks();
});

test("shows Google as connected when the API returns an identity", async () => {
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    json: async () => ({
      identities: [{ provider: "google", email: "sania@example.com" }],
      has_password: true,
    }),
  });

  renderWithToast(<ConnectedAccounts />);

  expect(await screen.findByText("Connected as sania@example.com")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /disconnect/i })).toBeInTheDocument();
});

test("offers to connect Google when nothing is linked", async () => {
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    json: async () => ({ identities: [], has_password: true }),
  });

  renderWithToast(<ConnectedAccounts />);

  expect(await screen.findByText("Not connected")).toBeInTheDocument();
});
