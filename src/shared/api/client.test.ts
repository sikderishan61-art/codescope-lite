import { ApiError, getJson } from "./client";

afterEach(() => vi.unstubAllGlobals());

describe("getJson", () => {
  it("returns parsed JSON on success", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ a: 1 }))));
    await expect(getJson<{ a: number }>("/x")).resolves.toEqual({ a: 1 });
    expect(fetch).toHaveBeenCalledWith("/api/v1/x", expect.anything());
  });

  it("throws ApiError with status on non-2xx", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("{}", { status: 500 })));
    await expect(getJson("/x")).rejects.toMatchObject({ status: 500 });
  });

  it("throws a friendly ApiError when the network fails", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fail")));
    await expect(getJson("/x")).rejects.toBeInstanceOf(ApiError);
  });
});
