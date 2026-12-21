/** Profile edit dialogs: named dialogs and label-associated fields. */
import { render, screen } from "@testing-library/react";
import ItemModal from "../pages/individual/components/ItemModal";
import AboutModal from "../pages/individual/components/AboutModal";
import PersonalInfoModal from "../pages/individual/components/PersonalInfoModal";

describe("profile edit dialogs", () => {
  test("the schema-driven item form names the dialog and labels every control", () => {
    render(
      <ItemModal
        isOpen
        onClose={jest.fn()}
        itemType="skills"
        itemData={null}
        onSave={jest.fn()}
        saving={false}
      />
    );

    expect(screen.getByRole("dialog", { name: "Add Skill" })).toBeInTheDocument();
    expect(screen.getByLabelText(/Skill Name/)).toHaveAttribute("id", "item-name");
    expect(screen.getByRole("button", { name: "Close" })).toBeInTheDocument();
  });

  test("the company search field is still label-addressable", () => {
    render(
      <ItemModal
        isOpen
        onClose={jest.fn()}
        itemType="experiences"
        itemData={null}
        onSave={jest.fn()}
        saving={false}
      />
    );

    expect(screen.getByLabelText(/Company/)).toHaveAttribute("id", "item-company");
  });

  test("about and personal info have named dialogs and labelled fields", () => {
    const { rerender } = render(
      <AboutModal
        isOpen
        onClose={jest.fn()}
        data={{ summary: "Hi there" }}
        onSave={jest.fn()}
        saving={false}
      />
    );
    expect(screen.getByRole("dialog", { name: "Edit About" })).toBeInTheDocument();
    expect(screen.getByLabelText("About you")).toHaveValue("Hi there");

    rerender(
      <PersonalInfoModal
        isOpen
        onClose={jest.fn()}
        data={{ name: "Ada Ahmed" }}
        onSave={jest.fn()}
        saving={false}
      />
    );
    expect(
      screen.getByRole("dialog", { name: "Edit Personal Information" })
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Full Name *")).toHaveValue("Ada Ahmed");
  });

  test("a saving submit button still has an accessible name", () => {
    render(
      <AboutModal
        isOpen
        onClose={jest.fn()}
        data={{}}
        onSave={jest.fn()}
        saving
      />
    );

    expect(screen.getByRole("button", { name: "Saving" })).toBeDisabled();
  });
});
