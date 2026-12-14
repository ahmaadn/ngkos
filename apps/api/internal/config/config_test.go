package config

import (
	"log/slog"
	"os"
	"path/filepath"
	"testing"
	"time"
)

func clearConfigEnv(t *testing.T) {
	t.Helper()
	keys := []string{
		"PORT", "ENV", "API_VERSION", "SCHEMA_VERSION", "ALLOWED_ORIGINS", "LOG_LEVEL",
		"DB_DSN", "DATABASE_URL", "DB_PATH", "DB_MODE",
		"TURSO_DATABASE_URL", "DB_REMOTE_URL", "TURSO_AUTH_TOKEN", "DB_AUTH_TOKEN",
		"DB_SYNC_ENABLED", "DB_SYNC_INTERVAL", "DB_SYNC_TIMEOUT", "DB_SYNC_PUSH_ON_WRITE",
		"DB_MAX_OPEN_CONNS", "DB_MAX_IDLE_CONNS", "DB_CONN_MAX_LIFETIME", "DB_PING_TIMEOUT", "DB_AUTO_MIGRATE",
		"JWT_SECRET_KEY", "JWT_ALGORITHM", "JWT_EXPIRES_IN", "JWT_REFRESH_SECRET", "JWT_REFRESH_EXPIRES_IN", "JWT_ISSUER", "JWT_AUDIENCE",
		"API_KEY_PREFIX", "API_KEY_HASH_SECRET", "API_KEY_DEFAULT_EXPIRES_DAYS",
		"SESSION_COOKIE_NAME", "SESSION_TTL", "SESSION_COOKIE_SECURE", "SESSION_COOKIE_SAMESITE", "SESSION_COOKIE_DOMAIN",
		"LOGIN_MAX_ATTEMPTS", "LOGIN_ATTEMPT_WINDOW", "PASSWORD_RESET_TTL",
		"AUTH_FIRST_USER_ONLY", "AUTH_REGISTER_RATE_LIMIT", "AUTH_REGISTER_RATE_WINDOW", "AUTH_LOGIN_RATE_LIMIT", "AUTH_LOGIN_RATE_WINDOW",
		"RESEND_API_KEY", "EMAIL_FROM", "EMAIL_REPLY_TO", "APP_BASE_URL",
		"EMAIL_TEMPLATE_PASSWORD_RESET", "EMAIL_TEMPLATE_WELCOME", "EMAIL_TEMPLATE_PASSWORD_CHANGED",
	}
	for _, k := range keys {
		t.Setenv(k, "")
	}
}

func TestLoadFromDefaults(t *testing.T) {
	clearConfigEnv(t)

	cfg, err := LoadFrom(filepath.Join(t.TempDir(), "missing.env"))
	if err != nil {
		t.Fatalf("LoadFrom() unexpected error: %v", err)
	}
	if cfg.Port != "8000" {
		t.Fatalf("Port = %q, want %q", cfg.Port, "8000")
	}
	if cfg.Addr() != ":8000" {
		t.Fatalf("Addr() = %q, want %q", cfg.Addr(), ":8000")
	}
	if cfg.APIVersion != "1.0.0" {
		t.Fatalf("APIVersion = %q, want %q", cfg.APIVersion, "1.0.0")
	}
	if cfg.SchemaVersion != 2 {
		t.Fatalf("SchemaVersion = %d, want 2", cfg.SchemaVersion)
	}
	if cfg.LogLevel != slog.LevelInfo {
		t.Fatalf("LogLevel = %v, want %v", cfg.LogLevel, slog.LevelInfo)
	}
	if cfg.ReadHeaderTimeout != 10*time.Second {
		t.Fatalf("ReadHeaderTimeout = %v, want 10s", cfg.ReadHeaderTimeout)
	}
	if cfg.Database.Path != "./data/ngkos.db" {
		t.Fatalf("Database.Path = %q, want ./data/ngkos.db", cfg.Database.Path)
	}
	if cfg.Database.Mode != DBModeLocal {
		t.Fatalf("Database.Mode = %q, want %q", cfg.Database.Mode, DBModeLocal)
	}
	if cfg.Database.SyncEnabled {
		t.Fatal("expected Database.SyncEnabled to default to false")
	}
	if cfg.Database.SyncInterval != 30*time.Second || cfg.Database.SyncTimeout != 10*time.Second || !cfg.Database.SyncPushOnWrite {
		t.Fatalf("unexpected sync defaults: %+v", cfg.Database)
	}
	if cfg.Database.MaxOpenConns != 1 || cfg.Database.MaxIdleConns != 1 {
		t.Fatalf("pool defaults = (%d, %d), want (1, 1)", cfg.Database.MaxOpenConns, cfg.Database.MaxIdleConns)
	}
	if cfg.Auth.JWT.Algorithm != "HS256" || cfg.Auth.JWT.ExpiresIn != 15*time.Minute || cfg.Auth.JWT.RefreshExpiresIn != 7*24*time.Hour {
		t.Fatalf("unexpected JWT defaults: %+v", cfg.Auth.JWT)
	}
	if cfg.Auth.APIKey.Prefix != "ngk_" || cfg.Auth.APIKey.DefaultExpiresDays != 90 {
		t.Fatalf("unexpected APIKey defaults: %+v", cfg.Auth.APIKey)
	}
	if cfg.Auth.Session.CookieName != "ngkos_session" || cfg.Auth.Session.TTL != 7*24*time.Hour || cfg.Auth.Session.CookieSameSite != "lax" {
		t.Fatalf("unexpected Session defaults: %+v", cfg.Auth.Session)
	}
	if cfg.Auth.RateLimit.RegisterMax != 5 || cfg.Auth.RateLimit.RegisterWindow != time.Minute || cfg.Auth.RateLimit.LoginMax != 10 || cfg.Auth.RateLimit.LoginWindow != time.Minute {
		t.Fatalf("unexpected RateLimit defaults: %+v", cfg.Auth.RateLimit)
	}
	if cfg.Email.From != "Ngkos <noreply@mail.ahmaadn.my.id>" || cfg.Email.AppBaseURL != "http://localhost:5173" {
		t.Fatalf("unexpected Email defaults: %+v", cfg.Email)
	}
	if cfg.Email.TemplatePasswordReset != "password-reset" || cfg.Email.TemplateWelcome != "welcome" || cfg.Email.TemplatePasswordChanged != "password-changed" {
		t.Fatalf("unexpected Email template defaults: %+v", cfg.Email)
	}
}

func TestLoadFromAuthConfig(t *testing.T) {
	clearConfigEnv(t)
	t.Setenv("JWT_SECRET_KEY", "0123456789abcdef0123456789abcdef")
	t.Setenv("JWT_ALGORITHM", "HS512")
	t.Setenv("JWT_EXPIRES_IN", "30m")
	t.Setenv("JWT_REFRESH_SECRET", "fedcba9876543210fedcba9876543210")
	t.Setenv("JWT_REFRESH_EXPIRES_IN", "14d")
	t.Setenv("JWT_ISSUER", "ngkos-prod")
	t.Setenv("JWT_AUDIENCE", "ngkos-web")
	t.Setenv("API_KEY_PREFIX", "ngk_live_")
	t.Setenv("API_KEY_HASH_SECRET", "abcdef0123456789abcdef0123456789")
	t.Setenv("API_KEY_DEFAULT_EXPIRES_DAYS", "365")
	t.Setenv("SESSION_COOKIE_NAME", "ngkos_sid")
	t.Setenv("SESSION_TTL", "10d")
	t.Setenv("SESSION_COOKIE_SECURE", "true")
	t.Setenv("SESSION_COOKIE_SAMESITE", "strict")
	t.Setenv("LOGIN_MAX_ATTEMPTS", "10")

	cfg, err := LoadFrom("")
	if err != nil {
		t.Fatalf("LoadFrom() error: %v", err)
	}
	if cfg.Auth.JWT.Algorithm != "HS512" || cfg.Auth.JWT.ExpiresIn != 30*time.Minute || cfg.Auth.JWT.RefreshExpiresIn != 14*24*time.Hour {
		t.Fatalf("unexpected JWT config: %+v", cfg.Auth.JWT)
	}
	if cfg.Auth.JWT.Issuer != "ngkos-prod" || cfg.Auth.JWT.Audience != "ngkos-web" {
		t.Fatalf("unexpected JWT issuer/audience: %+v", cfg.Auth.JWT)
	}
	if cfg.Auth.APIKey.Prefix != "ngk_live_" || cfg.Auth.APIKey.DefaultExpiresDays != 365 {
		t.Fatalf("unexpected APIKey config: %+v", cfg.Auth.APIKey)
	}
	if !cfg.Auth.Session.CookieSecure || cfg.Auth.Session.CookieSameSite != "strict" || cfg.Auth.Session.TTL != 10*24*time.Hour || cfg.Auth.Session.LoginMaxAttempts != 10 {
		t.Fatalf("unexpected Session config: %+v", cfg.Auth.Session)
	}
}

func TestLoadFromTursoSyncConfig(t *testing.T) {
	clearConfigEnv(t)
	t.Setenv("TURSO_DATABASE_URL", "libsql://ngkos-demo.turso.io")
	t.Setenv("TURSO_AUTH_TOKEN", "tok_123")
	t.Setenv("DB_SYNC_ENABLED", "true")
	t.Setenv("DB_SYNC_INTERVAL", "15s")
	t.Setenv("DB_SYNC_TIMEOUT", "20s")
	t.Setenv("DB_SYNC_PUSH_ON_WRITE", "false")

	cfg, err := LoadFrom("")
	if err != nil {
		t.Fatalf("LoadFrom() error: %v", err)
	}
	if cfg.Database.Mode != DBModeSync || !cfg.Database.SyncEnabled || cfg.Database.RemoteURL != "libsql://ngkos-demo.turso.io" || cfg.Database.AuthToken != "tok_123" {
		t.Fatalf("unexpected turso sync config: %+v", cfg.Database)
	}
	if cfg.Database.SyncInterval != 15*time.Second || cfg.Database.SyncTimeout != 20*time.Second || cfg.Database.SyncPushOnWrite {
		t.Fatalf("unexpected turso sync tuning config: %+v", cfg.Database)
	}
}

func TestLoadFromTursoRemoteConfig(t *testing.T) {
	clearConfigEnv(t)
	t.Setenv("DB_MODE", "remote")
	t.Setenv("TURSO_DATABASE_URL", "libsql://ngkos-remote.turso.io")
	t.Setenv("TURSO_AUTH_TOKEN", "tok_remote")

	cfg, err := LoadFrom("")
	if err != nil {
		t.Fatalf("LoadFrom() error: %v", err)
	}
	if cfg.Database.Mode != DBModeRemote || cfg.Database.SyncEnabled || cfg.Database.RemoteURL != "libsql://ngkos-remote.turso.io" || cfg.Database.AuthToken != "tok_remote" {
		t.Fatalf("unexpected turso remote config: %+v", cfg.Database)
	}
}

func TestLoadFromDotEnvAndOverride(t *testing.T) {
	clearConfigEnv(t)

	envFile := filepath.Join(t.TempDir(), ".env")
	content := "# comment\nPORT=9090\nLOG_LEVEL=debug\nALLOWED_ORIGINS=http://localhost:5173, http://localhost:3000\nDB_PATH=./data/dev.db\n"
	if err := os.WriteFile(envFile, []byte(content), 0o600); err != nil {
		t.Fatalf("WriteFile() error: %v", err)
	}

	// Unset keys set by clearConfigEnv so loadDotEnv can populate them, while ENV remains overridden.
	for _, k := range []string{"PORT", "LOG_LEVEL", "ALLOWED_ORIGINS", "DB_PATH"} {
		_ = os.Unsetenv(k)
	}
	t.Setenv("ENV", "staging")
	t.Cleanup(func() {
		for _, k := range []string{"PORT", "LOG_LEVEL", "ALLOWED_ORIGINS", "DB_PATH"} {
			_ = os.Unsetenv(k)
		}
	})

	cfg, err := LoadFrom(envFile)
	if err != nil {
		t.Fatalf("LoadFrom() unexpected error: %v", err)
	}
	if cfg.Env != "staging" {
		t.Fatalf("Env = %q, want %q", cfg.Env, "staging")
	}
	if cfg.Port != "9090" {
		t.Fatalf("Port = %q, want %q", cfg.Port, "9090")
	}
	if cfg.LogLevel != slog.LevelDebug {
		t.Fatalf("LogLevel = %v, want %v", cfg.LogLevel, slog.LevelDebug)
	}
	if len(cfg.AllowedOrigins) != 2 || cfg.AllowedOrigins[1] != "http://localhost:3000" {
		t.Fatalf("AllowedOrigins = %#v, want 2 origins", cfg.AllowedOrigins)
	}
	if cfg.Database.Path != "./data/dev.db" {
		t.Fatalf("Database.Path = %q, want ./data/dev.db", cfg.Database.Path)
	}
}

func TestLoadFromValidationErrors(t *testing.T) {
	t.Run("invalid port", func(t *testing.T) {
		clearConfigEnv(t)
		t.Setenv("PORT", "abc")
		if _, err := LoadFrom(""); err == nil {
			t.Fatal("expected error for invalid PORT")
		}
	})

	t.Run("invalid schema version", func(t *testing.T) {
		clearConfigEnv(t)
		t.Setenv("SCHEMA_VERSION", "0")
		if _, err := LoadFrom(""); err == nil {
			t.Fatal("expected error for non-positive SCHEMA_VERSION")
		}
	})

	t.Run("invalid jwt algorithm", func(t *testing.T) {
		clearConfigEnv(t)
		t.Setenv("JWT_ALGORITHM", "none")
		if _, err := LoadFrom(""); err == nil {
			t.Fatal("expected error for unsupported JWT_ALGORITHM")
		}
	})

	t.Run("placeholder secret rejected in production", func(t *testing.T) {
		clearConfigEnv(t)
		t.Setenv("ENV", "production")
		t.Setenv("JWT_SECRET_KEY", "ganti_dengan_64_karakter")
		if _, err := LoadFrom(""); err == nil {
			t.Fatal("expected error for placeholder JWT_SECRET_KEY in production")
		}
	})

	t.Run("sync enabled without remote url", func(t *testing.T) {
		clearConfigEnv(t)
		t.Setenv("DB_SYNC_ENABLED", "true")
		if _, err := LoadFrom(""); err == nil {
			t.Fatal("expected error when DB_SYNC_ENABLED=true without TURSO_DATABASE_URL")
		}
	})

	t.Run("remote mode without remote url", func(t *testing.T) {
		clearConfigEnv(t)
		t.Setenv("DB_MODE", "remote")
		if _, err := LoadFrom(""); err == nil {
			t.Fatal("expected error when DB_MODE=remote without TURSO_DATABASE_URL")
		}
	})

	t.Run("invalid db mode", func(t *testing.T) {
		clearConfigEnv(t)
		t.Setenv("DB_MODE", "mysql")
		if _, err := LoadFrom(""); err == nil {
			t.Fatal("expected error for unsupported DB_MODE")
		}
	})
}
