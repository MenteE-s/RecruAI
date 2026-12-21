/** Error state: announced, human message, retry. */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ErrorState from "../components/ui/ErrorState";

test("announces the failure and retries", () => {
  const onRetry = jest.fn();
  render(
    <ErrorState
      title="Could not load jobs"
      message="Network error"
      onRetry={onRetry}
    />
  );

  const alert = screen.getByRole("alert");
  expect(alert).toHaveTextContent("Could not load jobs");
  expect(alert).toHaveTextContent("Network error");

  userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(onRetry).toHaveBeenCalledTimes(1);
});

test("renders no retry button without a handler", () => {
  render(<ErrorState message="Offline" />);

  expect(screen.getByRole("alert")).toHaveTextContent("Offline");
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});
