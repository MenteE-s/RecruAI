import { ApiError, api } from "../utils/apiClient";

afterEach(() => {
  jest.restoreAllMocks();
});

test("returns parsed JSON on success and sends credentials", async () => {
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => ({ value: 1 }),
  });

  await expect(api.get("/api/thing")).resolves.toEqual({ value: 1 });

  const [url, init] = global.fetch.mock.calls[0];
  expect(url).toMatch(/\/api\/thing$/);
  expect(init.credentials).toBe("include");
  expect(init.method).toBe("GET");
});

test("serializes a JSON body for writes", async () => {
  global.fetch = jest.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => ({}),
  });

  await api.post("/api/thing", { a: 1 });

  const [, init] = global.fetch.mock.calls[0];
  expect(init.method).toBe("POST");
  expect(init.headers["Content-Type"]).toBe("application/json");
  expect(init.body).toBe('{"a":1}');
});

test("normalizes HTTP errors into ApiError with the server code", async () => {
  global.fetch = jest.fn().mockResolvedValue({
    ok: false,
    status: 401,
    json: async () => ({ error: "Invalid code", code: "invalid_mfa_code" }),
  });

  await expect(api.post("/api/auth/mfa/verify", {})).rejects.toMatchObject({
    name: "ApiError",
    status: 401,
    code: "invalid_mfa_code",
    message: "Invalid code",
  });
});

test("network failures become ApiError, aborts stay aborts", async () => {
  global.fetch = jest.fn().mockRejectedValue(new TypeError("failed"));
  await expect(api.get("/api/thing")).rejects.toBeInstanceOf(ApiError);

  const abort = new Error("aborted");
  abort.name = "AbortError";
  global.fetch = jest.fn().mockRejectedValue(abort);
  await expect(api.get("/api/thing")).rejects.toBe(abort);
});
