// Package config loads and validates runtime configuration from environment variables.
package config

import (
	"fmt"
	"log/slog"
	"strings"
	"time"
)

// Config holds the runtime settings for the API server.
type Config struct {
	Env               string
	Port              string
	APIVersion        string
	SchemaVersion     int
	AllowedOrigins    []string
	ReadHeaderTimeout time.Duration
	ReadTimeout       time.Duration
	WriteTimeout      time.Duration
	IdleTimeout       time.Duration
	ShutdownTimeout   time.Duration
	LogLevel          slog.Level
	Database          DatabaseConfig
	Auth              AuthConfig
	Email             EmailConfig
}

// EmailConfig configures outbound transactional email delivery via Resend.
type EmailConfig struct {
	ResendAPIKey            string
	From                    string
	ReplyTo                 string
	AppBaseURL              string
	TemplatePasswordReset   string
	TemplateWelcome         string
	TemplatePasswordChanged string
}

// Supported database connection modes.
const (
	DBModeLocal  = "local"
	DBModeSync   = "sync"
	DBModeRemote = "remote"
)

// DatabaseConfig configures the Turso database connection.
type DatabaseConfig struct {
	Mode            string
	DSN             string
	Path            string
	RemoteURL       string
	AuthToken       string
	SyncEnabled     bool
	SyncInterval    time.Duration
	SyncTimeout     time.Duration
	SyncPushOnWrite bool
	MaxOpenConns    int
	MaxIdleConns    int
	ConnMaxLifetime time.Duration
	PingTimeout     time.Duration
	AutoMigrate     bool
}

// AuthConfig configures JWT, API key, web session cookie, and auth rate-limit settings.
type AuthConfig struct {
	FirstUserOnly bool
	JWT           JWTConfig
	APIKey        APIKeyConfig
	Session       SessionConfig
	RateLimit     RateLimitConfig
}

// RateLimitConfig configures HTTP per-IP rate limiting for public auth endpoints.
type RateLimitConfig struct {
	RegisterMax    int
	RegisterWindow time.Duration
	LoginMax       int
	LoginWindow    time.Duration
}

// JWTConfig configures HMAC JWT access and refresh token generation and verification.
type JWTConfig struct {
	SecretKey        string
	Algorithm        string
	ExpiresIn        time.Duration
	RefreshSecret    string
	RefreshExpiresIn time.Duration
	Issuer           string
	Audience         string
}

// APIKeyConfig configures prefixed CLI API token generation and hashing.
type APIKeyConfig struct {
	Prefix             string
	HashSecret         string
	DefaultExpiresDays int
}

// SessionConfig configures browser HttpOnly session cookies, rate limits, and password resets.
type SessionConfig struct {
	CookieName         string
	TTL                time.Duration
	CookieSecure       bool
	CookieSameSite     string
	CookieDomain       string
	LoginMaxAttempts   int
	LoginAttemptWindow time.Duration
	PasswordResetTTL   time.Duration
}

// Load reads configuration from the environment, loading a local .env file if present.
func Load() (*Config, error) {
	return LoadFrom(".env")
}

// LoadFrom reads configuration from the environment after optionally loading dotenvPath.
func LoadFrom(dotenvPath string) (*Config, error) {
	if dotenvPath != "" {
		if err := loadDotEnv(dotenvPath); err != nil {
			return nil, fmt.Errorf("load %s: %w", dotenvPath, err)
		}
	}

	var p envParser
	env := p.str("ENV", "development")
	isProd := strings.EqualFold(env, "production")

	syncEnabled := p.bool("DB_SYNC_ENABLED", false)
	defaultDBMode := DBModeLocal
	if syncEnabled {
		defaultDBMode = DBModeSync
	}
	dbMode := p.oneOf("DB_MODE", defaultDBMode, false, DBModeLocal, DBModeSync, DBModeRemote)
	if dbMode == DBModeSync {
		syncEnabled = true
	} else if dbMode == DBModeRemote {
		syncEnabled = false
	}

	cfg := &Config{
		Env:               env,
		Port:              p.port("PORT", "8000"),
		APIVersion:        p.str("API_VERSION", "1.0.0"),
		SchemaVersion:     p.intMin("SCHEMA_VERSION", 2, 1),
		AllowedOrigins:    splitCSV(p.str("ALLOWED_ORIGINS", "http://localhost:5173")),
		ReadHeaderTimeout: p.duration("READ_HEADER_TIMEOUT", 10*time.Second),
		ReadTimeout:       p.duration("READ_TIMEOUT", 15*time.Second),
		WriteTimeout:      p.duration("WRITE_TIMEOUT", 30*time.Second),
		IdleTimeout:       p.duration("IDLE_TIMEOUT", 60*time.Second),
		ShutdownTimeout:   p.duration("SHUTDOWN_TIMEOUT", 10*time.Second),
		LogLevel:          p.logLevel("LOG_LEVEL", "info"),
		Database: DatabaseConfig{
			Mode:            dbMode,
			DSN:             p.str("DB_DSN", p.str("DATABASE_URL", "")),
			Path:            p.str("DB_PATH", "./data/ngkos.db"),
			RemoteURL:       p.str("TURSO_DATABASE_URL", p.str("DB_REMOTE_URL", "")),
			AuthToken:       p.str("TURSO_AUTH_TOKEN", p.str("DB_AUTH_TOKEN", "")),
			SyncEnabled:     syncEnabled,
			SyncInterval:    p.duration("DB_SYNC_INTERVAL", 30*time.Second),
			SyncTimeout:     p.duration("DB_SYNC_TIMEOUT", 10*time.Second),
			SyncPushOnWrite: p.bool("DB_SYNC_PUSH_ON_WRITE", true),
			MaxOpenConns:    p.intMin("DB_MAX_OPEN_CONNS", 1, 1),
			MaxIdleConns:    p.intMin("DB_MAX_IDLE_CONNS", 1, 0),
			ConnMaxLifetime: p.duration("DB_CONN_MAX_LIFETIME", 5*time.Minute),
			PingTimeout:     p.duration("DB_PING_TIMEOUT", 5*time.Second),
			AutoMigrate:     p.bool("DB_AUTO_MIGRATE", true),
		},
		Auth: AuthConfig{
			FirstUserOnly: p.bool("AUTH_FIRST_USER_ONLY", false),
			JWT: JWTConfig{
				SecretKey:        p.secret("JWT_SECRET_KEY", isProd),
				Algorithm:        p.oneOf("JWT_ALGORITHM", "HS256", true, "HS256", "HS384", "HS512"),
				ExpiresIn:        p.duration("JWT_EXPIRES_IN", 15*time.Minute),
				RefreshSecret:    p.secret("JWT_REFRESH_SECRET", isProd),
				RefreshExpiresIn: p.duration("JWT_REFRESH_EXPIRES_IN", 7*24*time.Hour),
				Issuer:           p.str("JWT_ISSUER", "ngkos-api"),
				Audience:         p.str("JWT_AUDIENCE", "ngkos-client"),
			},
			APIKey: APIKeyConfig{
				Prefix:             p.nonBlank("API_KEY_PREFIX", "ngk_"),
				HashSecret:         p.secret("API_KEY_HASH_SECRET", isProd),
				DefaultExpiresDays: p.intMin("API_KEY_DEFAULT_EXPIRES_DAYS", 90, 0),
			},
			Session: SessionConfig{
				CookieName:         p.nonBlank("SESSION_COOKIE_NAME", "ngkos_session"),
				TTL:                p.duration("SESSION_TTL", 7*24*time.Hour),
				CookieSecure:       p.bool("SESSION_COOKIE_SECURE", isProd),
				CookieSameSite:     p.oneOf("SESSION_COOKIE_SAMESITE", "lax", false, "lax", "strict", "none"),
				CookieDomain:       p.str("SESSION_COOKIE_DOMAIN", ""),
				LoginMaxAttempts:   p.intMin("LOGIN_MAX_ATTEMPTS", 5, 1),
				LoginAttemptWindow: p.duration("LOGIN_ATTEMPT_WINDOW", 15*time.Minute),
				PasswordResetTTL:   p.duration("PASSWORD_RESET_TTL", 30*time.Minute),
			},
			RateLimit: RateLimitConfig{
				RegisterMax:    p.intMin("AUTH_REGISTER_RATE_LIMIT", 5, 1),
				RegisterWindow: p.duration("AUTH_REGISTER_RATE_WINDOW", time.Minute),
				LoginMax:       p.intMin("AUTH_LOGIN_RATE_LIMIT", 10, 1),
				LoginWindow:    p.duration("AUTH_LOGIN_RATE_WINDOW", time.Minute),
			},
		},
		Email: EmailConfig{
			ResendAPIKey:            p.str("RESEND_API_KEY", ""),
			From:                    p.nonBlank("EMAIL_FROM", "Ngkos <noreply@mail.ahmaadn.my.id>"),
			ReplyTo:                 p.str("EMAIL_REPLY_TO", ""),
			AppBaseURL:              strings.TrimRight(p.str("APP_BASE_URL", "http://localhost:5173"), "/"),
			TemplatePasswordReset:   p.nonBlank("EMAIL_TEMPLATE_PASSWORD_RESET", "password-reset"),
			TemplateWelcome:         p.nonBlank("EMAIL_TEMPLATE_WELCOME", "welcome"),
			TemplatePasswordChanged: p.nonBlank("EMAIL_TEMPLATE_PASSWORD_CHANGED", "password-changed"),
		},
	}
	if p.err != nil {
		return nil, p.err
	}
	if (cfg.Database.Mode == DBModeSync || cfg.Database.Mode == DBModeRemote) && strings.TrimSpace(cfg.Database.RemoteURL) == "" {
		return nil, fmt.Errorf("DB_MODE=%s requires TURSO_DATABASE_URL (or DB_REMOTE_URL) to be set", cfg.Database.Mode)
	}
	return cfg, nil
}

// Addr returns the TCP listen address in ":port" form.
func (c *Config) Addr() string {
	return ":" + c.Port
}
