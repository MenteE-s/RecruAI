/** Job filters kept in the URL: read, merge, and never drop other params. */
import { EMPTY_FILTERS, filtersFromParams, mergeFilterParams } from "../utils/jobFilters";

test("reads only the filter keys, defaulting to empty", () => {
  const params = new URLSearchParams("location=Remote&tab=applied");

  expect(filtersFromParams(params)).toEqual({
    ...EMPTY_FILTERS,
    location: "Remote",
  });
  expect(filtersFromParams(new URLSearchParams())).toEqual(EMPTY_FILTERS);
});

test("merging keeps unrelated params and removes cleared filters", () => {
  const current = new URLSearchParams("location=Remote&country=PK&post=7");

  const next = mergeFilterParams(current, {
    location: "",
    country: "PK",
    time: "7d",
  });

  expect(next.get("post")).toBe("7");
  expect(next.has("location")).toBe(false);
  expect(next.get("country")).toBe("PK");
  expect(next.get("time")).toBe("7d");
  // The original params object is not mutated.
  expect(current.get("location")).toBe("Remote");
});

test("blank values are dropped rather than stored", () => {
  const next = mergeFilterParams(new URLSearchParams(), { location: "   " });

  expect(next.toString()).toBe("");
});
