import { afterEach, describe, expect, it, vi } from "vitest";
import { publicUrl } from "../utils/publicUrl";
import { ENTERPRISE_UI_CONFIG_PATH } from "./config";
import { fetchWeknoraEmbedUrl } from "./fetchConfig";

function jsonResponse(body: unknown, init?: ResponseInit): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
    ...init,
  });
}

describe("fetchWeknoraEmbedUrl", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("requests the public config with cache: no-store", async () => {
    const fetchImpl = vi.fn(async () =>
      jsonResponse({
        weknoraEmbedUrl: "https://kb.example.com/platform/knowledge-bases",
      }),
    );
    await expect(fetchWeknoraEmbedUrl({ fetchImpl })).resolves.toBe(
      "https://kb.example.com/platform/knowledge-bases",
    );
    expect(fetchImpl).toHaveBeenCalledWith(
      publicUrl(ENTERPRISE_UI_CONFIG_PATH),
      expect.objectContaining({
        cache: "no-store",
        headers: { Accept: "application/json" },
      }),
    );
  });

  it("fails closed on missing files, HTML fallbacks, bad JSON, and invalid URLs", async () => {
    await expect(
      fetchWeknoraEmbedUrl({
        fetchImpl: vi.fn(async () => new Response("nope", { status: 404 })),
      }),
    ).resolves.toBeNull();

    await expect(
      fetchWeknoraEmbedUrl({
        fetchImpl: vi.fn(
          async () =>
            new Response("<!doctype html><html><body>app</body></html>", {
              status: 200,
              headers: { "Content-Type": "text/html" },
            }),
        ),
      }),
    ).resolves.toBeNull();

    await expect(
      fetchWeknoraEmbedUrl({
        fetchImpl: vi.fn(
          async () =>
            new Response("<html>spa</html>", {
              status: 200,
              headers: { "Content-Type": "application/json" },
            }),
        ),
      }),
    ).resolves.toBeNull();

    await expect(
      fetchWeknoraEmbedUrl({
        fetchImpl: vi.fn(
          async () =>
            new Response("{not json", {
              status: 200,
              headers: { "Content-Type": "application/json" },
            }),
        ),
      }),
    ).resolves.toBeNull();

    await expect(
      fetchWeknoraEmbedUrl({
        fetchImpl: vi.fn(async () =>
          jsonResponse({ weknoraEmbedUrl: "/relative" }),
        ),
      }),
    ).resolves.toBeNull();

    await expect(
      fetchWeknoraEmbedUrl({
        fetchImpl: vi.fn(async () => jsonResponse({ weknoraEmbedUrl: null })),
      }),
    ).resolves.toBeNull();
  });

  it("fails closed when the request times out", async () => {
    vi.useFakeTimers();
    const fetchImpl = vi.fn(
      (_url: RequestInfo | URL, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        }),
    );
    const pending = fetchWeknoraEmbedUrl({ fetchImpl, timeoutMs: 30 });
    await vi.advanceTimersByTimeAsync(30);
    await expect(pending).resolves.toBeNull();
  });
});
