/** The theme toggle must actually apply the .dark class Tailwind reads. */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ThemeProvider, useTheme } from "../components/theme/ThemeContext";

function Toggle() {
  const { theme, cycleTheme } = useTheme();
  return <button onClick={cycleTheme}>theme: {theme}</button>;
}

afterEach(() => {
  document.documentElement.classList.remove("dark");
  localStorage.clear();
});

test("cycles system -> light -> dark and applies the class", () => {
  localStorage.clear();
  render(
    <ThemeProvider>
      <Toggle />
    </ThemeProvider>
  );
  const button = screen.getByRole("button");
  expect(button).toHaveTextContent("theme: system");

  userEvent.click(button);
  expect(button).toHaveTextContent("theme: light");
  expect(document.documentElement.classList.contains("dark")).toBe(false);

  userEvent.click(button);
  expect(button).toHaveTextContent("theme: dark");
  expect(document.documentElement.classList.contains("dark")).toBe(true);
  expect(localStorage.getItem("recruai-theme")).toBe("dark");

  userEvent.click(button);
  expect(button).toHaveTextContent("theme: system");
});
