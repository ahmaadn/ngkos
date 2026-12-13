export interface AuthUser {
  id: string;
  name: string;
  email: string;
  avatar_url?: string | null;
}

export interface AuthSession {
  user: AuthUser;
  access_token: string;
  expires_at: string;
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

export interface IAuthService {
  getSession(): Promise<AuthSession | null>;
  login(input: LoginInput): Promise<AuthSession>;
  register(input: RegisterInput): Promise<AuthSession>;
  logout(): Promise<void>;
  refreshSession(): Promise<AuthSession | null>;
}

const NOT_IMPLEMENTED_MSG =
  "Integrasi autentikasi backend belum tersedia pada mode penyimpanan lokal.";

export const authService: IAuthService = {
  async getSession(): Promise<AuthSession | null> {
    return null;
  },

  async login(): Promise<AuthSession> {
    throw new Error(NOT_IMPLEMENTED_MSG);
  },

  async register(): Promise<AuthSession> {
    throw new Error(NOT_IMPLEMENTED_MSG);
  },

  async logout(): Promise<void> {
    // No-op in local-only mode
  },

  async refreshSession(): Promise<AuthSession | null> {
    return null;
  },
};
