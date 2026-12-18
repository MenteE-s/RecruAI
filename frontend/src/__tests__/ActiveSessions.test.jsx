import React from "react";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import ActiveSessions from "../components/auth/ActiveSessions";
import { ToastProvider } from "../components/ui/ToastContext";

const renderPage = (ui) =>
  render(
    <MemoryRouter>
      <ToastProvider>{ui}</ToastProvider>
    </MemoryRouter>
  );

afterEach(() => {
  jest.restoreAllMocks();
});

test("lists sessions, marks the current one, and never shows token hashes", async () => {
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    json: async () => ({
      sessions: [
        {
          id: "family-1",
          user_agent:
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0 Safari/537.36",
          ip_address: "203.0.113.10",
          last_used_at: "2026-12-17T10:00:00Z",
          current: true,
        },
        {
          id: "family-2",
          user_agent:
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) Mobile Safari/604.1",
          ip_address: "198.51.100.4",
          last_used_at: "2026-12-16T08:00:00Z",
          current: false,
        },
      ],
    }),
  });

  renderPage(<ActiveSessions />);

  expect(await screen.findByText(/Chrome on Windows/)).toBeInTheDocument();
  expect(screen.getByText(/Safari on iOS/)).toBeInTheDocument();
  expect(screen.getByText(/this device/i)).toBeInTheDocument();
  expect(screen.queryByText(/token_hash/i)).not.toBeInTheDocument();
  expect(screen.getAllByRole("button", { name: /sign out/i })).toHaveLength(2);
});
