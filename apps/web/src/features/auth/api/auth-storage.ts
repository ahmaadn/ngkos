import { setApiAccessToken } from "@/lib/api/client";

export const AUTH_STORAGE_KEY = "ngkos.web.auth";

export interface StoredAuthUser {
  id: string;
  name: string;
  email: string;
  is_active?: boolean;
  created_at?: string;
}

export interface StoredAuthData {
  access_token: string;
  refresh_token: string;
  expires_at: string;
  user: StoredAuthUser;
}

export function readStoredAuth(): StoredAuthData | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(AUTH_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<StoredAuthData>;
    if (
      !parsed ||
      typeof parsed.access_token !== "string" ||
      !parsed.user ||
      typeof parsed.user.email !== "string"
    ) {
      return null;
    }
    return {
      access_token: parsed.access_token,
      refresh_token:
        typeof parsed.refresh_token === "string" ? parsed.refresh_token : "",
      expires_at:
        typeof parsed.expires_at === "string" ? parsed.expires_at : "",
      user: parsed.user,
    };
  } catch {
    return null;
  }
}

export function writeStoredAuth(data: StoredAuthData): void {
  setApiAccessToken(data.access_token || null);
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(data));
  } catch {
    // Ignore storage write errors
  }
}

export function clearStoredAuth(): void {
  setApiAccessToken(null);
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(AUTH_STORAGE_KEY);
  } catch {
    // Ignore storage removal errors
  }
}

// Hydrate Bearer token on initial module load if stored in browser
const initialAuth = readStoredAuth();
if (initialAuth?.access_token) {
  setApiAccessToken(initialAuth.access_token);
}
