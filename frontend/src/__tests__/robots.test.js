import { setRobotsMeta } from "../utils/robots";

afterEach(() => {
  document.head.querySelectorAll('meta[name="robots"]').forEach((el) => el.remove());
});

test("sets an indexable directive by default", () => {
  setRobotsMeta(true);

  expect(document.querySelector('meta[name="robots"]').content).toBe(
    "index,follow"
  );
});

test("flips to noindex for a profile hidden from search", () => {
  setRobotsMeta(true);
  setRobotsMeta(false);

  const tags = document.head.querySelectorAll('meta[name="robots"]');
  expect(tags).toHaveLength(1);
  expect(tags[0].content).toBe("noindex,nofollow");
});
