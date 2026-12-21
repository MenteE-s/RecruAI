/** Confirm dialog: named, described, and both actions callable. */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ConfirmDialog from "../components/ui/ConfirmDialog";

function renderDialog(props = {}) {
  const handlers = { onConfirm: jest.fn(), onCancel: jest.fn() };
  render(
    <ConfirmDialog
      open
      title="Withdraw this application?"
      message="You will no longer be considered."
      confirmLabel="Withdraw application"
      danger
      {...handlers}
      {...props}
    />
  );
  return handlers;
}

test("is a named and described dialog", () => {
  renderDialog();

  const dialog = screen.getByRole("dialog");
  expect(dialog).toHaveAccessibleName("Withdraw this application?");
  expect(dialog).toHaveAccessibleDescription("You will no longer be considered.");
});

test("confirm and cancel call their handlers", () => {
  const { onConfirm, onCancel } = renderDialog();

  userEvent.click(screen.getByRole("button", { name: "Withdraw application" }));
  expect(onConfirm).toHaveBeenCalledTimes(1);

  userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(onCancel).toHaveBeenCalledTimes(1);
});

test("busy disables both actions and says so", () => {
  renderDialog({ busy: true });

  expect(screen.getByRole("button", { name: "Working…" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Cancel" })).toBeDisabled();
});

test("Escape cancels", () => {
  const { onCancel } = renderDialog();

  userEvent.keyboard("{Escape}");

  expect(onCancel).toHaveBeenCalled();
});

test("closed renders nothing", () => {
  renderDialog({ open: false });

  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});
