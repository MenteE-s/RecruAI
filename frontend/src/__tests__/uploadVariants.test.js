/**
 * Width-capped upload variants: the backend generates and caches the resized
 * copy on demand, so the helper only has to build a safe URL.
 */
import { getUploadUrl, getUploadVariantUrl } from "../utils/auth";

describe("upload variant URLs", () => {
  const original = process.env.REACT_APP_API_BASE_URL;

  beforeAll(() => {
    process.env.REACT_APP_API_BASE_URL = "http://api.test";
  });

  afterAll(() => {
    process.env.REACT_APP_API_BASE_URL = original;
  });

  test("appends an allowed width", () => {
    expect(getUploadVariantUrl("/uploads/a/b.webp", 128)).toBe(
      "http://api.test/uploads/a/b.webp?w=128"
    );
  });

  test("unsupported widths fall back to the original", () => {
    expect(getUploadVariantUrl("/uploads/a/b.webp", 64)).toBe(
      getUploadUrl("/uploads/a/b.webp")
    );
  });

  test("empty paths stay empty", () => {
    expect(getUploadVariantUrl(null, 128)).toBe("");
  });
});
