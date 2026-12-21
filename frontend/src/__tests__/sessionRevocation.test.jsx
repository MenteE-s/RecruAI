/** Active sessions, revocation side: other device, current device, cancel. */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import ActiveSessions from "../components/auth/ActiveSessions";
import { ToastProvider } from "../components/ui/ToastContext";
import { api } from "../utils/apiClient";
import { clearLocalAuth } from "../utils/auth";

jest.mock("../utils/apiClient", () => ({ api: { get: jest.fn(), del: jest.fn() } }));
jest.mock("../utils/auth", () => ({
  ...jest.requireActual("../utils/auth"),
  clearLocalAuth: jest.fn(),
}));

const SESSIONS = [
  {
    id: "fam-current",
    current: true,
    user_agent: "Mozilla/5.0 (Windows NT 10.0) Chrome/120",
    ip_address: "203.0.113.9",
    last_used_at: "2026-12-21T09:00:00Z",
  },
  {
    id: "fam-phone",
    current: false,
    user_agent: "Mozilla/5.0 (iPhone) Safari/604",
    ip_address: "198.51.100.4",
    last_used_at: "2026-12-20T18:00:00Z",
  },
];

function renderSessions() {
  return render(
    <MemoryRouter initialEntries={["/settings"]}>
      <ToastProvider>
        <Routes>
          <Route path="/settings" element={<ActiveSessions />} />
          <Route path="/signin" element={<p>Signed out</p>} />
        </Routes>
      </ToastProvider>
    </MemoryRouter>
  );
}

beforeEach(() => {
  api.get.mockReset();
  api.del.mockReset();
  clearLocalAuth.mockReset();
  window.confirm = jest.fn(() => true);
});

test("revoking another device signs it out and reloads", async () => {
  api.get.mockResolvedValue({ sessions: SESSIONS });
  api.del.mockResolvedValue({ message: "Session revoked" });

  renderSessions();
  await screen.findByText(/Safari on iOS/);

  userEvent.click(screen.getAllByRole("button", { name: /Sign out/ })[1]);

  await waitFor(() =>
    expect(api.del).toHaveBeenCalledWith("/api/auth/sessions/fam-phone")
  );
  await waitFor(() => expect(api.get).toHaveBeenCalledTimes(2));
  expect(clearLocalAuth).not.toHaveBeenCalled();
});

test("revoking the current device clears the session and leaves for sign-in", async () => {
  api.get.mockResolvedValue({ sessions: SESSIONS });
  api.del.mockResolvedValue({ message: "Session revoked" });

  renderSessions();
  await screen.findByText(/Chrome on Windows/);

  userEvent.click(screen.getAllByRole("button", { name: /Sign out/ })[0]);

  expect(await screen.findByText("Signed out")).toBeInTheDocument();
  expect(clearLocalAuth).toHaveBeenCalled();
});

test("cancelling the confirmation does nothing", async () => {
  window.confirm = jest.fn(() => false);
  api.get.mockResolvedValue({ sessions: SESSIONS });

  renderSessions();
  await screen.findByText(/Safari on iOS/);

  userEvent.click(screen.getAllByRole("button", { name: /Sign out/ })[1]);

  expect(api.del).not.toHaveBeenCalled();
});
