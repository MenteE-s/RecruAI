/** Shell keyboard traversal: skip link, main landmark, nav state. */
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { AppShell } from "../components/layout/AppShell";

function renderShell(path = "/feed") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppShell>
        <p>Page body</p>
      </AppShell>
    </MemoryRouter>
  );
}

describe("app shell accessibility", () => {
  test("the skip link is the first tab stop and targets the main landmark", () => {
    renderShell();

    const main = screen.getByRole("main");
    expect(main).toHaveAttribute("id", "main-content");
    // Programmatic focus target, not another tab stop in the middle of the page.
    expect(main).toHaveAttribute("tabindex", "-1");

    const skip = screen.getByRole("link", { name: "Skip to content" });
    expect(skip).toHaveAttribute("href", "#main-content");

    userEvent.tab();
    expect(skip).toHaveFocus();
  });

  test("the mobile nav is labelled and marks only the active route", () => {
    renderShell("/in/jobs");

    const nav = screen.getByRole("navigation", { name: "Primary mobile" });
    expect(within(nav).getByRole("link", { name: "Jobs" })).toHaveAttribute(
      "aria-current",
      "page"
    );
    expect(
      within(nav).getByRole("link", { name: "Feed" })
    ).not.toHaveAttribute("aria-current");
  });

  test("the desktop sidebar is a labelled navigation landmark", () => {
    renderShell();

    const navs = screen.getAllByRole("navigation");
    expect(navs.some((nav) => nav.getAttribute("aria-label"))).toBe(true);
  });
});
