import React from "react";
import { render, screen } from "@testing-library/react";
import GoogleSignInButton from "../components/auth/GoogleSignInButton";
import { ToastProvider } from "../components/ui/ToastContext";

const renderWithToast = (ui) => render(<ToastProvider>{ui}</ToastProvider>);

test("renders nothing when no Google client id is configured", () => {
  delete process.env.REACT_APP_GOOGLE_CLIENT_ID;
  renderWithToast(<GoogleSignInButton />);
  expect(screen.queryByText("or")).toBeNull();
});

test("renders the divider when a Google client id is configured", () => {
  process.env.REACT_APP_GOOGLE_CLIENT_ID = "test-client-id.apps.googleusercontent.com";
  renderWithToast(<GoogleSignInButton />);
  expect(screen.getByText("or")).toBeInTheDocument();
});
