/**
 * URL <-> filter object for the job discovery panel.
 *
 * Filters in the URL survive reloads, back/forward and sharing, and unrelated
 * query parameters (a post id, a tab) are never dropped by a filter change.
 */

export const EMPTY_FILTERS = { location: "", country: "", time: "" };
export const FILTER_KEYS = Object.keys(EMPTY_FILTERS);

/** Only the filter keys, defaulted to "". */
export function filtersFromParams(searchParams) {
  const filters = { ...EMPTY_FILTERS };
  for (const key of FILTER_KEYS) {
    filters[key] = searchParams?.get?.(key) || "";
  }
  return filters;
}

/** Current params with only the filter keys replaced (empty removes them). */
export function mergeFilterParams(searchParams, filters) {
  const params = new URLSearchParams(searchParams || undefined);
  for (const key of FILTER_KEYS) {
    const value = String(filters?.[key] || "").trim();
    if (value) params.set(key, value);
    else params.delete(key);
  }
  return params;
}
