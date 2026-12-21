import { test, expect } from "@playwright/test";

/** Stand in for Google Identity Services: same surface the component uses. */
async function mockGis(page) {
  await page.route("**/gsi/client*", (route) =>
    route.fulfill({
      contentType: "application/javascript",
      body: `
        window.google = { accounts: { id: {
          initialize: (config) => { window.__gisConfig = config; },
          renderButton: (el) => {
            el.innerHTML = '<button id="fake-gis">Continue with Google</button>';
          },
        } } };
      `,
    })
  );
}

test("sign-in page renders and rejects empty submission", async ({ page }) => {
  await page.goto("/signin");
  await expect(page.getByRole("heading", { name: /sign in/i })).toBeVisible();
  const submit = page.getByRole("button", { name: /sign in/i });
  await submit.click();
  // The form should stay on the page (no navigation) when credentials are missing.
  await expect(page).toHaveURL(/signin/);
});

test("public landing page loads", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle(/recruai/i);
});

test("google sign-in button comes from GIS with consent copy", async ({ page }) => {
  // No real Google script (and no network) in CI.
  await mockGis(page);

  await page.goto("/signin");

  await expect(page.locator("#fake-gis")).toBeVisible();
  await expect(page.getByText(/By continuing with Google/i)).toBeVisible();
});

test("google sign-up button is mounted on the register page", async ({ page }) => {
  await mockGis(page);

  await page.goto("/register");

  await expect(page.locator("#fake-gis")).toBeVisible();
  await expect(page.getByText(/By continuing with Google/i)).toBeVisible();
});
