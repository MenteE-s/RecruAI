/** Password checklist and strength meter stay in step with the policy. */
import {
  PASSWORD_RULES,
  STRENGTH_LABELS,
  passwordChecks,
  passwordStrength,
  strengthTone,
} from "../utils/passwordStrength";

test("each rule is reported individually", () => {
  const checks = passwordChecks("Abc1");

  expect(checks.map((c) => [c.id, c.met])).toEqual([
    ["length", false],
    ["upper", true],
    ["lower", true],
    ["digit", true],
  ]);
});

test("a fully valid password meets every rule", () => {
  expect(passwordChecks("TestPass123").every((c) => c.met)).toBe(true);
});

test("strength grows with the rules and caps at 5", () => {
  expect(passwordStrength("")).toBe(0);
  expect(passwordStrength("abc")).toBe(1); // lower only
  expect(passwordStrength("Abc1")).toBe(3); // short: no length
  expect(passwordStrength("Abcd1234")).toBe(4);
  expect(passwordStrength("Abcd1234!xyz")).toBe(5);
  expect(passwordStrength("Abcd1234!xyz-longer")).toBe(5);
});

test("every strength has a label and a tone", () => {
  for (let score = 0; score <= 5; score += 1) {
    expect(STRENGTH_LABELS[score]).toBeDefined();
    expect(strengthTone(score)).toMatch(/^bg-/);
  }
  expect(PASSWORD_RULES.length).toBe(4);
});
