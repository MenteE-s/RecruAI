/** Sign-in errors: announced and tied to the fields that failed. */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import SignIn from "../pages/SignIn";
import { ToastProvider } from "../components/ui/ToastContext";
import { api } from "../utils/apiClient";

jest.mock("../utils/apiClient", () => ({ api: { post: jest.fn() } }));
jest.mock("../components/auth/GoogleSignInButton", () => () => null);
jest.mock("../utils/auth", () => ({
  ...jest.requireActual("../utils/auth"),
  verifyTokenWithServer: jest.fn().mockResolvedValue(null),
}));

function renderSignIn() {
  return render(
    <MemoryRouter initialEntries={["/signin"]}>
      <ToastProvider>
        <SignIn />
      </ToastProvider>
    </MemoryRouter>
  );
}

test("a failed sign-in is announced and described by the fields", async () => {
  api.post.mockRejectedValue({ status: 401, message: "Invalid email or password" });
  renderSignIn();

  userEvent.type(screen.getByLabelText("Email"), "candidate@example.com");
  userEvent.type(screen.getByLabelText("Password"), "wrong-password");
  userEvent.click(screen.getByRole("button", { name: "Sign in" }));

  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("Invalid email or password");
  expect(alert).toHaveAttribute("id", "signin-error");

  for (const label of ["Email", "Password"]) {
    const field = screen.getByLabelText(label);
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAttribute("aria-describedby", "signin-error");
  }
});

test("an expired session is explained on the sign-in page", async () => {
  window.history.pushState({}, "", "/signin?expired=1");
  try {
    renderSignIn();

    expect(
      await screen.findByText(/session expired or was revoked/i)
    ).toBeInTheDocument();
  } finally {
    window.history.pushState({}, "", "/");
  }
});

test("a lockout shows a countdown instead of a dead end", async () => {
  api.post.mockRejectedValue({
    status: 423,
    message: "Account is temporarily locked",
    payload: { retry_after: 90 },
  });
  renderSignIn();

  userEvent.type(screen.getByLabelText("Email"), "locked@example.com");
  userEvent.type(screen.getByLabelText("Password"), "wrong-password");
  userEvent.click(screen.getByRole("button", { name: "Sign in" }));

  expect(
    await screen.findByRole("button", { name: /Try again in 1:30/ })
  ).toBeDisabled();
});
