import {
  clearStoredAuth,
  readStoredAuth,
  writeStoredAuth,
  type StoredAuthData,
} from "@/features/auth/api/auth-storage";
import {
  ApiError,
  apiClient,
  setRefreshTokenHandler,
} from "@/lib/api/client";

export interface AuthUser {
  id: string;
  name: string;
  email: string;
  avatar_url?: string | null;
}

export interface AuthSession {
  user: AuthUser;
  access_token: string;
  refresh_token?: string;
  expires_at: string;
}

export interface OnboardingStatus {
  needs_onboarding: boolean;
  has_users: boolean;
}

export interface LoginInput {
  email: string;
  password: string;
}

export interface RegisterInput {
  name: string;
  email: string;
  password: string;
}

export interface PasswordResetConfirmInput {
  token: string;
  newPassword: string;
}

export interface IAuthService {
  getOnboardingStatus(): Promise<OnboardingStatus>;
  getSession(): Promise<AuthSession | null>;
  login(input: LoginInput): Promise<AuthSession>;
  register(input: RegisterInput): Promise<AuthSession>;
  logout(): Promise<void>;
  refreshSession(): Promise<AuthSession | null>;
  requestPasswordReset(email: string): Promise<{ message: string }>;
  confirmPasswordReset(input: PasswordResetConfirmInput): Promise<void>;
}

interface BackendUserProfile {
  id: number | string;
  name: string;
  email: string;
  is_active?: boolean;
  created_at?: string;
}

interface BackendAuthResponse {
  access_token?: string;
  refresh_token?: string;
  token_type?: string;
  expires_in?: number;
  user: BackendUserProfile;
}

interface BackendIdentityResponse {
  user: BackendUserProfile;
  auth_method: string;
  api_key_id?: number | null;
}

function toAuthSession(
  res: BackendAuthResponse,
  existingRefreshToken = ""
): AuthSession {
  const expiresInMs = (res.expires_in ?? 900) * 1000;
  const expiresAt = new Date(Date.now() + expiresInMs).toISOString();
  const accessToken = res.access_token ?? "";
  const refreshToken = res.refresh_token ?? existingRefreshToken;

  const stored: StoredAuthData = {
    access_token: accessToken,
    refresh_token: refreshToken,
    expires_at: expiresAt,
    user: {
      id: String(res.user.id),
      name: res.user.name,
      email: res.user.email,
      is_active: res.user.is_active,
      created_at: res.user.created_at,
    },
  };
  writeStoredAuth(stored);

  return {
    user: {
      id: stored.user.id,
      name: stored.user.name,
      email: stored.user.email,
    },
    access_token: accessToken,
    refresh_token: refreshToken,
    expires_at: expiresAt,
  };
}

export const authService: IAuthService = {
  async getOnboardingStatus(): Promise<OnboardingStatus> {
    return apiClient.get<OnboardingStatus>("/auth/onboarding", {
      skipAuthRefresh: true,
      suppressUnauthorized: true,
    });
  },

  async getSession(): Promise<AuthSession | null> {
    const stored = readStoredAuth();
    try {
      const me = await apiClient.get<BackendIdentityResponse>("/auth/me", {
        skipAuthRefresh: !stored?.refresh_token,
        suppressUnauthorized: !stored?.refresh_token,
      });
      const current = readStoredAuth();
      const user: AuthUser = {
        id: String(me.user.id),
        name: me.user.name,
        email: me.user.email,
      };
      if (current) {
        writeStoredAuth({
          ...current,
          user: {
            id: user.id,
            name: user.name,
            email: user.email,
            is_active: me.user.is_active,
            created_at: me.user.created_at,
          },
        });
      }
      return {
        user,
        access_token: current?.access_token ?? "",
        refresh_token: current?.refresh_token,
        expires_at: current?.expires_at ?? "",
      };
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearStoredAuth();
        return null;
      }
      throw err;
    }
  },

  async login(input: LoginInput): Promise<AuthSession> {
    const res = await apiClient.post<BackendAuthResponse>(
      "/auth/login",
      input,
      { skipAuthRefresh: true, suppressUnauthorized: true }
    );
    return toAuthSession(res);
  },

  async register(input: RegisterInput): Promise<AuthSession> {
    const res = await apiClient.post<BackendAuthResponse>(
      "/auth/register",
      input,
      { skipAuthRefresh: true, suppressUnauthorized: true }
    );
    return toAuthSession(res);
  },

  async refreshSession(): Promise<AuthSession | null> {
    const stored = readStoredAuth();
    if (!stored?.refresh_token) {
      clearStoredAuth();
      return null;
    }
    try {
      const res = await apiClient.post<BackendAuthResponse>(
        "/auth/refresh",
        { refresh_token: stored.refresh_token },
        { skipAuthRefresh: true, suppressUnauthorized: true }
      );
      return toAuthSession(res, stored.refresh_token);
    } catch {
      clearStoredAuth();
      return null;
    }
  },

  async logout(): Promise<void> {
    const stored = readStoredAuth();
    try {
      await apiClient.post<void>(
        "/auth/logout",
        stored?.refresh_token
          ? { refresh_token: stored.refresh_token }
          : undefined,
        { skipAuthRefresh: true, suppressUnauthorized: true }
      );
    } catch {
      // Always clear client credentials even if logout endpoint fails
    }
    clearStoredAuth();
  },

  async requestPasswordReset(email: string): Promise<{ message: string }> {
    return apiClient.post<{ message: string }>(
      "/auth/password-reset/request",
      { email },
      { skipAuthRefresh: true, suppressUnauthorized: true }
    );
  },

  async confirmPasswordReset(input: PasswordResetConfirmInput): Promise<void> {
    await apiClient.post<void>(
      "/auth/password-reset/confirm",
      {
        token: input.token,
        new_password: input.newPassword,
      },
      { skipAuthRefresh: true, suppressUnauthorized: true }
    );
  },
};

// Wire automatic token refresh into the shared API client
setRefreshTokenHandler(async () => {
  const refreshed = await authService.refreshSession();
  return refreshed?.access_token ? refreshed.access_token : null;
});
