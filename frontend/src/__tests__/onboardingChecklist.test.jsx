/** Onboarding checklist: server progress, accessible meter, dismiss. */
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import OnboardingChecklist from "../components/onboarding/OnboardingChecklist";
import { api } from "../utils/apiClient";

jest.mock("../utils/apiClient", () => ({ api: { get: jest.fn() } }));

const PROGRESS = {
  completed: 2,
  total: 6,
  all_done: false,
  next_step: { id: "profile_basics", label: "Add a headline or summary", to: "/in/profile" },
  steps: [
    { id: "verify_email", label: "Verify your email", to: "/settings", done: true },
    { id: "profile_basics", label: "Add a headline or summary", to: "/in/profile", done: false },
  ],
};

function renderChecklist() {
  return render(
    <MemoryRouter>
      <OnboardingChecklist />
    </MemoryRouter>
  );
}

beforeEach(() => {
  localStorage.clear();
  api.get.mockReset();
});

test("shows server progress and links each step", async () => {
  api.get.mockResolvedValue(PROGRESS);
  renderChecklist();

  expect(await screen.findByRole("heading", { name: "Get set up" })).toBeInTheDocument();
  expect(screen.getByText(/2 of 6 done/)).toBeInTheDocument();
  expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "33");
  expect(screen.getByRole("link", { name: /Verify your email/ })).toHaveAttribute("href", "/settings");
  expect(screen.getByRole("link", { name: /Add a headline/ })).toHaveAttribute("href", "/in/profile");
});

test("dismissing hides it and is remembered", async () => {
  api.get.mockResolvedValue(PROGRESS);
  const { unmount } = renderChecklist();

  userEvent.click(await screen.findByRole("button", { name: "Dismiss setup checklist" }));
  expect(screen.queryByRole("heading", { name: "Get set up" })).not.toBeInTheDocument();
  expect(localStorage.getItem("recruai-onboarding-dismissed")).toBe("1");

  // A fresh mount stays hidden.
  unmount();
  renderChecklist();
  await waitFor(() => expect(api.get).toHaveBeenCalledTimes(2));
  expect(screen.queryByRole("heading", { name: "Get set up" })).not.toBeInTheDocument();
});

test("renders nothing when everything is done or the request fails", async () => {
  api.get.mockResolvedValue({ ...PROGRESS, all_done: true });
  const { unmount } = renderChecklist();
  await waitFor(() => expect(api.get).toHaveBeenCalled());
  expect(screen.queryByRole("heading", { name: "Get set up" })).not.toBeInTheDocument();

  unmount();
  api.get.mockRejectedValue(new Error("offline"));
  renderChecklist();
  await waitFor(() => expect(api.get).toHaveBeenCalledTimes(2));
  expect(screen.queryByRole("heading", { name: "Get set up" })).not.toBeInTheDocument();
});
