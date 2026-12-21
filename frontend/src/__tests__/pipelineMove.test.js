/** Pipeline board moves: immutable, all-or-nothing, no-op when unknown. */
import { moveBetweenStages } from "../utils/pipelineMove";

const card = (id) => ({ application: { id } });
const stages = {
  applied: [card(1), card(2)],
  screening: [card(3)],
};

test("moves the card between stages", () => {
  const next = moveBetweenStages(stages, 1, "applied", "screening");

  expect(next.applied).toEqual([card(2)]);
  expect(next.screening).toEqual([card(3), card(1)]);
});

test("does not mutate the input", () => {
  const before = JSON.stringify(stages);
  moveBetweenStages(stages, 1, "applied", "screening");

  expect(JSON.stringify(stages)).toBe(before);
});

test("returns the same object for a no-op or an unknown card", () => {
  expect(moveBetweenStages(stages, 1, "applied", "applied")).toBe(stages);
  expect(moveBetweenStages(stages, 99, "applied", "screening")).toBe(stages);
});

test("creates a missing target stage", () => {
  const next = moveBetweenStages(stages, 3, "screening", "hired");

  expect(next.hired).toEqual([card(3)]);
  expect(next.screening).toEqual([]);
});
