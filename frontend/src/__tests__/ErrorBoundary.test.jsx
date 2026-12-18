import React from "react";
import { render, screen } from "@testing-library/react";
import ErrorBoundary from "../components/ErrorBoundary";

function Boom() {
  throw new Error("boom");
}

test("renders a recoverable fallback when a child throws", () => {
  const spy = jest.spyOn(console, "error").mockImplementation(() => {});
  render(
    <ErrorBoundary>
      <Boom />
    </ErrorBoundary>
  );
  expect(screen.getByText("Something went wrong")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /reload page/i })).toBeInTheDocument();
  spy.mockRestore();
});

test("reports the crash to the backend without breaking the fallback", () => {
  const spy = jest.spyOn(console, "error").mockImplementation(() => {});
  const sendBeacon = jest.fn(() => true);
  Object.defineProperty(navigator, "sendBeacon", {
    value: sendBeacon,
    configurable: true,
  });

  render(
    <ErrorBoundary>
      <Boom />
    </ErrorBoundary>
  );

  expect(screen.getByText("Something went wrong")).toBeInTheDocument();
  expect(sendBeacon).toHaveBeenCalledTimes(1);
  const [url, blob] = sendBeacon.mock.calls[0];
  expect(url).toMatch(/\/api\/client-errors$/);
  expect(blob).toBeInstanceOf(Blob);
  spy.mockRestore();
});
