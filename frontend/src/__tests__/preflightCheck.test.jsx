/** Pre-flight device check: counts, permission test, denial message. */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import PreflightCheck from "../components/interviews/PreflightCheck";

function setMediaDevices(value) {
  Object.defineProperty(window.navigator, "mediaDevices", {
    value,
    configurable: true,
  });
}

const stop = jest.fn();

beforeEach(() => {
  stop.mockClear();
});

afterEach(() => {
  delete window.navigator.mediaDevices;
});

test("lists the available devices", async () => {
  setMediaDevices({
    enumerateDevices: jest.fn().mockResolvedValue([
      { kind: "videoinput" },
      { kind: "audioinput" },
      { kind: "audioinput" },
    ]),
    getUserMedia: jest.fn(),
  });

  render(<PreflightCheck />);

  expect(await screen.findByText(/1 camera/)).toBeInTheDocument();
  expect(screen.getByText(/2 mics/)).toBeInTheDocument();
});

test("a successful test releases the devices", async () => {
  const getUserMedia = jest.fn().mockResolvedValue({ getTracks: () => [{ stop }] });
  setMediaDevices({
    enumerateDevices: jest.fn().mockResolvedValue([]),
    getUserMedia,
  });
  render(<PreflightCheck />);

  userEvent.click(screen.getByRole("button", { name: /Test camera/ }));

  expect(
    await screen.findByRole("button", { name: /Camera & mic work/ })
  ).toBeInTheDocument();
  expect(getUserMedia).toHaveBeenCalledWith({ audio: true, video: true });
  expect(stop).toHaveBeenCalledTimes(1);
});

test("a permission denial is explained", async () => {
  const denied = Object.assign(new Error("denied"), { name: "NotAllowedError" });
  setMediaDevices({
    enumerateDevices: jest.fn().mockResolvedValue([]),
    getUserMedia: jest.fn().mockRejectedValue(denied),
  });
  render(<PreflightCheck />);

  userEvent.click(screen.getByRole("button", { name: /Test camera/ }));

  expect(await screen.findByRole("alert")).toHaveTextContent(/blocked/i);
});

test("an unsupported browser disables the test", () => {
  setMediaDevices(undefined);

  render(<PreflightCheck />);

  expect(screen.getByRole("alert")).toHaveTextContent(/cannot access/i);
  expect(screen.getByRole("button")).toBeDisabled();
});
