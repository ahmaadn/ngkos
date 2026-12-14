import { env } from "@/lib/env";

export interface ApiErrorDetail {
  field: string;
  reason: string;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code?: string;
  readonly details?: ApiErrorDetail[];
  readonly data: unknown;

  constructor(
    status: number,
    message: string,
    data?: unknown,
    code?: string,
    details?: ApiErrorDetail[]
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
    this.data = data;
  }
}

type UnauthorizedHandler = () => void;
type RefreshTokenHandler = () => Promise<string | null>;

let onUnauthorized: UnauthorizedHandler | null = null;
let onRefreshToken: RefreshTokenHandler | null = null;
let inFlightRefresh: Promise<string | null> | null = null;
let accessToken: string | null = null;

export function setApiAccessToken(token: string | null): void {
  accessToken = token;
}

export function getApiAccessToken(): string | null {
  return accessToken;
}

export function setUnauthorizedHandler(handler: UnauthorizedHandler | null): void {
  onUnauthorized = handler;
}

export function setRefreshTokenHandler(handler: RefreshTokenHandler | null): void {
  onRefreshToken = handler;
}

export interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  params?: Record<string, string | number | boolean | null | undefined>;
  skipAuthRefresh?: boolean;
  suppressUnauthorized?: boolean;
}

const AUTH_SKIP_REFRESH_PATHS = new Set([
  "/auth/login",
  "/auth/register",
  "/auth/refresh",
  "/auth/logout",
  "/auth/onboarding",
  "/auth/password-reset/request",
  "/auth/password-reset/confirm",
]);

function normalizePath(path: string): string {
  return path.startsWith("/") ? path : `/${path}`;
}

function buildUrl(
  path: string,
  params?: Record<string, string | number | boolean | null | undefined>
): string {
  const base = env.VITE_API_BASE_URL.replace(/\/+$/, "");
  const cleanPath = normalizePath(path);
  const url = new URL(`${base}${cleanPath}`);

  if (params) {
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== null && value !== "") {
        url.searchParams.set(key, String(value));
      }
    }
  }

  return url.toString();
}

function extractApiError(
  status: number,
  errorData: unknown
): { message: string; code?: string; details?: ApiErrorDetail[] } {
  if (typeof errorData === "object" && errorData !== null) {
    if (
      "error" in errorData &&
      typeof (errorData as { error: unknown }).error === "object" &&
      (errorData as { error: unknown }).error !== null
    ) {
      const errBody = (
        errorData as {
          error: {
            code?: unknown;
            message?: unknown;
            details?: unknown;
          };
        }
      ).error;
      const message =
        typeof errBody.message === "string" && errBody.message.trim() !== ""
          ? errBody.message
          : `Request gagal dengan status ${status}`;
      const code = typeof errBody.code === "string" ? errBody.code : undefined;
      const details = Array.isArray(errBody.details)
        ? (errBody.details as ApiErrorDetail[])
        : undefined;
      return { message, code, details };
    }

    if (
      "detail" in errorData &&
      typeof (errorData as { detail: unknown }).detail === "string"
    ) {
      return { message: (errorData as { detail: string }).detail };
    }
  }

  return { message: `Request gagal dengan status ${status}` };
}

async function runSingleFlightRefresh(): Promise<string | null> {
  if (!onRefreshToken) {
    return null;
  }
  if (!inFlightRefresh) {
    inFlightRefresh = onRefreshToken().finally(() => {
      inFlightRefresh = null;
    });
  }
  return inFlightRefresh;
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {}
): Promise<T> {
  const {
    body,
    params,
    headers: customHeaders,
    skipAuthRefresh = false,
    suppressUnauthorized = false,
    ...init
  } = options;

  const cleanPath = normalizePath(path);
  const headers = new Headers(customHeaders);
  if (body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  const response = await fetch(buildUrl(cleanPath, params), {
    credentials: "include",
    ...init,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (response.status === 401) {
    const canTryRefresh =
      !skipAuthRefresh &&
      !AUTH_SKIP_REFRESH_PATHS.has(cleanPath) &&
      onRefreshToken !== null;

    if (canTryRefresh) {
      let refreshedToken: string | null;
      try {
        refreshedToken = await runSingleFlightRefresh();
      } catch {
        refreshedToken = null;
      }

      if (refreshedToken) {
        const retryHeaders = new Headers(customHeaders);
        if (body !== undefined && !retryHeaders.has("Content-Type")) {
          retryHeaders.set("Content-Type", "application/json");
        }
        retryHeaders.set("Authorization", `Bearer ${refreshedToken}`);

        return apiRequest<T>(cleanPath, {
          ...options,
          headers: retryHeaders,
          skipAuthRefresh: true,
        });
      }

      if (!suppressUnauthorized) {
        onUnauthorized?.();
      }
    } else if (
      !suppressUnauthorized &&
      !AUTH_SKIP_REFRESH_PATHS.has(cleanPath)
    ) {
      onUnauthorized?.();
    }
  }

  if (!response.ok) {
    let errorData: unknown = null;
    try {
      errorData = await response.json();
    } catch {
      // Ignore non-JSON error responses
    }
    const parsed = extractApiError(response.status, errorData);
    throw new ApiError(
      response.status,
      parsed.message,
      errorData,
      parsed.code,
      parsed.details
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const apiClient = {
  get: <T>(path: string, options?: RequestOptions) =>
    apiRequest<T>(path, { ...options, method: "GET" }),
  post: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    apiRequest<T>(path, { ...options, method: "POST", body }),
  put: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    apiRequest<T>(path, { ...options, method: "PUT", body }),
  patch: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    apiRequest<T>(path, { ...options, method: "PATCH", body }),
  delete: <T>(path: string, options?: RequestOptions) =>
    apiRequest<T>(path, { ...options, method: "DELETE" }),
};
