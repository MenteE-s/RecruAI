/** Draft autosave: round trip, clearing, cap, and broken storage. */
import { clearDraft, draftKey, loadDraft, MAX_DRAFT_LENGTH, saveDraft } from "../utils/draft";

beforeEach(() => localStorage.clear());

test("keys are scoped per thing", () => {
  expect(draftKey("interview-answer", 7)).not.toBe(draftKey("interview-answer", 8));
  expect(draftKey("interview-answer", 7)).toContain("7");
});

test("saves, loads and clears", () => {
  const key = draftKey("interview-answer", 1);

  saveDraft(key, "half an answer");
  expect(loadDraft(key)).toBe("half an answer");

  saveDraft(key, "");
  expect(loadDraft(key)).toBe("");

  saveDraft(key, "again");
  clearDraft(key);
  expect(loadDraft(key)).toBe("");
});

test("long drafts are capped", () => {
  const key = draftKey("interview-answer", 2);

  saveDraft(key, "x".repeat(MAX_DRAFT_LENGTH + 100));

  expect(loadDraft(key)).toHaveLength(MAX_DRAFT_LENGTH);
});

test("broken storage never throws", () => {
  const getItem = jest.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
    throw new Error("blocked");
  });
  const setItem = jest.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw new Error("full");
  });

  expect(loadDraft("any")).toBe("");
  expect(() => saveDraft("any", "text")).not.toThrow();
  expect(() => clearDraft("any")).not.toThrow();

  getItem.mockRestore();
  setItem.mockRestore();
});
