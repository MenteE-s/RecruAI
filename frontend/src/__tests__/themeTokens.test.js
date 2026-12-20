/**
 * The 3001 components style themselves with semantic tokens. A missing token
 * silently generates no CSS, so a component looks "unstyled" instead of
 * broken - this pins the vocabulary and class-based dark mode.
 */
const config = require("../../tailwind.config");

const SEMANTIC = ["surface", "ink", "line", "brand", "brand-action", "brand-text"];

test("dark mode follows the class the app toggles", () => {
  expect(config.darkMode).toBe("class");
});

test("every semantic color token the UI uses is defined", () => {
  const colors = config.theme.extend.colors;
  for (const token of SEMANTIC) {
    expect(colors[token]).toBeDefined();
  }
});

test("the elevation scale and near-white gray steps exist", () => {
  const { boxShadow, colors } = config.theme.extend;
  for (const shadow of ["s5", "s10", "s15"]) {
    expect(boxShadow[shadow]).toBeDefined();
  }
  expect(colors.gray[0]).toBeDefined();
  expect(colors.gray[25]).toBeDefined();
});

test("the brand accent is still driven by one CSS variable", () => {
  const colors = config.theme.extend.colors;
  expect(colors.brand).toContain("--brand-hue");
  expect(colors.blue[600]).toContain("--brand-hue");
});
