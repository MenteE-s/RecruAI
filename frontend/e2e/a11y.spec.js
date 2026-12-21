/**
 * WCAG A/AA sweep with axe-core (already a transitive dependency; injected
 * directly so no new package is needed).
 *
 * Any violation fails with the rule, impact and the first offending nodes.
 */
import { test, expect } from "@playwright/test";
import path from "node:path";
import { readFileSync } from "node:fs";

// Playwright runs from the frontend package root.
const axeSource = readFileSync(
  path.resolve(process.cwd(), "node_modules/axe-core/axe.min.js"),
  "utf8"
);

async function axeViolations(page) {
  await page.addScriptTag({ content: axeSource });
  return page.evaluate(async () => {
    const results = await window.axe.run(document, {
      runOnly: {
        type: "tag",
        values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"],
      },
    });
    return results.violations.map((violation) => ({
      id: violation.id,
      impact: violation.impact,
      help: violation.help,
      nodes: violation.nodes.slice(0, 5).map((node) => ({
        target: node.target.join(" "),
        html: node.html,
        summary: node.failureSummary,
      })),
    }));
  });
}

const PAGES = [
  ["sign-in", "/signin"],
  ["register", "/register"],
  ["landing", "/"],
];

for (const [name, path] of PAGES) {
  test(`${name} has no WCAG A/AA violations`, async ({ page }) => {
    await page.goto(path);
    const violations = await axeViolations(page);
    if (violations.length) {
      // The assertion below shows a terse diff; print the full context.
      console.log(JSON.stringify(violations, null, 2));
    }
    expect(violations).toEqual([]);
  });
}
