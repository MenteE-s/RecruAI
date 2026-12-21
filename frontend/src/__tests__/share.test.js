/** Clipboard/share helpers: native first, honest fallback, no false success. */
import { copyText, shareOrCopy } from "../utils/share";

function setNavigatorProperty(name, value) {
  Object.defineProperty(window.navigator, name, { value, configurable: true });
}

afterEach(() => {
  delete window.navigator.clipboard;
  delete window.navigator.share;
  delete document.execCommand;
});

test("copyText uses the clipboard API when available", async () => {
  const writeText = jest.fn().mockResolvedValue();
  setNavigatorProperty("clipboard", { writeText });

  expect(await copyText("hello")).toBe(true);
  expect(writeText).toHaveBeenCalledWith("hello");
});

test("copyText falls back to execCommand when the clipboard is denied", async () => {
  setNavigatorProperty("clipboard", {
    writeText: jest.fn().mockRejectedValue(new Error("denied")),
  });
  document.execCommand = jest.fn().mockReturnValue(true);

  expect(await copyText("hello")).toBe(true);
  expect(document.execCommand).toHaveBeenCalledWith("copy");
});

test("copyText reports failure instead of pretending", async () => {
  document.execCommand = jest.fn().mockReturnValue(false);

  expect(await copyText("hello")).toBe(false);
});

test("shareOrCopy prefers the native share sheet", async () => {
  const share = jest.fn().mockResolvedValue();
  setNavigatorProperty("share", share);

  expect(await shareOrCopy({ title: "t", url: "https://x" })).toBe("shared");
  expect(share).toHaveBeenCalledWith({ title: "t", text: undefined, url: "https://x" });
});

test("shareOrCopy treats a cancelled sheet as cancelled, not an error", async () => {
  const abort = Object.assign(new Error("cancel"), { name: "AbortError" });
  setNavigatorProperty("share", jest.fn().mockRejectedValue(abort));

  expect(await shareOrCopy({ url: "https://x" })).toBe("cancelled");
});

test("shareOrCopy falls back to copying when sharing fails", async () => {
  setNavigatorProperty("share", jest.fn().mockRejectedValue(new Error("nope")));
  setNavigatorProperty("clipboard", { writeText: jest.fn().mockResolvedValue() });

  expect(await shareOrCopy({ url: "https://x" })).toBe("copied");
});

test("shareOrCopy reports failure when nothing works", async () => {
  document.execCommand = jest.fn().mockReturnValue(false);

  expect(await shareOrCopy({ url: "https://x" })).toBe("failed");
});
