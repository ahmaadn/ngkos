import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  ApiError,
  apiClient,
  setApiAccessToken,
  setRefreshTokenHandler,
  setUnauthorizedHandler,
} from "@/lib/api/client";

describe("apiClient auth refresh and error handling", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    setApiAccessToken("expired-token");
    setRefreshTokenHandler(null);
    setUnauthorizedHandler(null);
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    setApiAccessToken(null);
    setRefreshTokenHandler(null);
    setUnauthorizedHandler(null);
    vi.restoreAllMocks();
  });

  it("parses apps/api error envelope into ApiError", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: "VALIDATION_ERROR",
            message: "Input tidak valid.",
            details: [{ field: "email", reason: "must be valid" }],
          },
        }),
        { status: 422, headers: { "Content-Type": "application/json" } }
      )
    );

    await expect(apiClient.get("/books")).rejects.toMatchObject({
      name: "ApiError",
      status: 422,
      code: "VALIDATION_ERROR",
      message: "Input tidak valid.",
      details: [{ field: "email", reason: "must be valid" }],
    });
  });

  it("deduplicates concurrent 401 refresh calls and retries requests", async () => {
    const fetchMock = vi.fn(async (_url: RequestInfo | URL, init?: RequestInit) => {
      const headers = new Headers(init?.headers);
      if (headers.get("Authorization") === "Bearer fresh-token") {
        return new Response(JSON.stringify({ items: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(
        JSON.stringify({
          error: { code: "UNAUTHORIZED", message: "Token expired" },
        }),
        { status: 401, headers: { "Content-Type": "application/json" } }
      );
    });
    globalThis.fetch = fetchMock as typeof fetch;

    const refreshSpy = vi.fn(async () => {
      setApiAccessToken("fresh-token");
      return "fresh-token";
    });
    const unauthorizedSpy = vi.fn();

    setRefreshTokenHandler(refreshSpy);
    setUnauthorizedHandler(unauthorizedSpy);

    const [res1, res2] = await Promise.all([
      apiClient.get<{ items: unknown[] }>("/books"),
      apiClient.get<{ items: unknown[] }>("/auth/me"),
    ]);

    expect(res1.items).toEqual([]);
    expect(res2.items).toEqual([]);
    expect(refreshSpy).toHaveBeenCalledTimes(1);
    expect(unauthorizedSpy).not.toHaveBeenCalled();
  });

  it("triggers unauthorized handler (auto-logout) when refresh fails", async () => {
    globalThis.fetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          error: { code: "UNAUTHORIZED", message: "Token expired" },
        }),
        { status: 401, headers: { "Content-Type": "application/json" } }
      )
    );

    const refreshSpy = vi.fn(async () => null);
    const unauthorizedSpy = vi.fn();

    setRefreshTokenHandler(refreshSpy);
    setUnauthorizedHandler(unauthorizedSpy);

    await expect(apiClient.get("/books")).rejects.toBeInstanceOf(ApiError);
    expect(refreshSpy).toHaveBeenCalledTimes(1);
    expect(unauthorizedSpy).toHaveBeenCalledTimes(1);
  });
});
