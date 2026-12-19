/** Accessible dialog: name/description, focus trap, Escape, focus restore. */
import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import Modal from "../components/ui/Modal";

function Harness() {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <button onClick={() => setOpen(true)}>Open dialog</button>
      <Modal
        open={open}
        onClose={() => setOpen(false)}
        labelledBy="dialog-title"
        describedBy="dialog-desc"
      >
        <h2 id="dialog-title">Confirm action</h2>
        <p id="dialog-desc">This cannot be undone.</p>
        <button>First</button>
        <button>Last</button>
      </Modal>
    </div>
  );
}

function openDialog() {
  const trigger = screen.getByRole("button", { name: "Open dialog" });
  userEvent.click(trigger);
  return trigger;
}

describe("accessible modal", () => {
  test("exposes its name and description and moves focus inside", () => {
    render(<Harness />);
    openDialog();

    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(dialog).toHaveAccessibleName("Confirm action");
    expect(dialog).toHaveAccessibleDescription("This cannot be undone.");
    expect(screen.getByRole("button", { name: "First" })).toHaveFocus();
  });

  test("Tab and Shift+Tab stay inside the dialog", () => {
    render(<Harness />);
    openDialog();

    const first = screen.getByRole("button", { name: "First" });
    const last = screen.getByRole("button", { name: "Last" });

    last.focus();
    fireEvent.keyDown(last, { key: "Tab" });
    expect(first).toHaveFocus();

    fireEvent.keyDown(first, { key: "Tab", shiftKey: true });
    expect(last).toHaveFocus();
  });

  test("Escape closes it and focus returns to the trigger", () => {
    render(<Harness />);
    const trigger = openDialog();

    fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });

  test("a backdrop click closes it but a click inside does not", () => {
    render(<Harness />);
    openDialog();

    const dialog = screen.getByRole("dialog");
    userEvent.click(dialog);
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    userEvent.click(screen.getByTestId("modal-overlay"));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});
