import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  clearStoredAuth,
  readStoredAuth,
} from "@/features/auth/api/auth-storage";

describe("authService", () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    vi.resetModules();
    vi.stubEnv("VITE_API_BASE_URL", "http://localhost:8000/api/v1");
    clearStoredAuth();
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    vi.unstubAllEnvs();
    clearStoredAuth();
    vi.restoreAllMocks();
  });

  it("checks onboarding, registers first user, refreshes, and logs out", async () => {
    const fetchMock = vi.fn(async (url: RequestInfo | URL) => {
      const urlStr = String(url);
      if (urlStr.endsWith("/auth/onboarding")) {
        return new Response(
          JSON.stringify({ needs_onboarding: true, has_users: false }),
          { status: 200 }
        );
      }
      if (urlStr.endsWith("/auth/register")) {
        return new Response(
          JSON.stringify({
            access_token: "acc-1",
            refresh_token: "ref-1",
            token_type: "Bearer",
            expires_in: 900,
            user: {
              id: 2,
              name: "Ahmad",
              email: "ahmad@example.com",
              is_active: true,
              created_at: "2026-12-14T14:00:00Z",
            },
          }),
          { status: 201 }
        );
      }
      if (urlStr.endsWith("/auth/refresh")) {
        return new Response(
          JSON.stringify({
            access_token: "acc-2",
            refresh_token: "ref-2",
            token_type: "Bearer",
            expires_in: 900,
            user: {
              id: 2,
              name: "Ahmad",
              email: "ahmad@example.com",
            },
          }),
          { status: 200 }
        );
      }
      if (urlStr.endsWith("/auth/logout")) {
        return new Response(null, { status: 204 });
      }
      return new Response(null, { status: 404 });
    });
    globalThis.fetch = fetchMock as typeof fetch;

    const { authService } = await import("@/features/auth/api/auth-service");

    const onboarding = await authService.getOnboardingStatus();
    expect(onboarding).toEqual({ needs_onboarding: true, has_users: false });

    const session = await authService.register({
      name: "Ahmad",
      email: "ahmad@example.com",
      password: "password-aman-123",
    });
    expect(session.access_token).toBe("acc-1");
    expect(readStoredAuth()?.refresh_token).toBe("ref-1");

    const refreshed = await authService.refreshSession();
    expect(refreshed?.access_token).toBe("acc-2");
    expect(readStoredAuth()?.refresh_token).toBe("ref-2");

    await authService.logout();
    expect(readStoredAuth()).toBeNull();
  });
});
