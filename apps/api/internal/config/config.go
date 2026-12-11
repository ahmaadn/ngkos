// Package config loads and validates runtime configuration from environment variables.
package config

import (
	"bufio"
	"fmt"
	"log/slog"
	"os"
	"strconv"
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
}

// DatabaseConfig configures the Turso database connection.
type DatabaseConfig struct {
	DSN             string
	Path            string
	RemoteURL       string
	AuthToken       string
	SyncEnabled     bool
	MaxOpenConns    int
	MaxIdleConns    int
	ConnMaxLifetime time.Duration
	PingTimeout     time.Duration
	AutoMigrate     bool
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
	port := p.str("PORT", "8000")
	if err := validatePort("PORT", port); err != nil {
		return nil, err
	}

	logLevel, err := parseLogLevel(p.str("LOG_LEVEL", "info"))
	if err != nil {
		return nil, err
	}

	cfg := &Config{
		Env:               p.str("ENV", "development"),
		Port:              port,
		APIVersion:        p.str("API_VERSION", "1.0.0"),
		SchemaVersion:     p.intMin("SCHEMA_VERSION", 2, 1),
		AllowedOrigins:    splitCSV(p.str("ALLOWED_ORIGINS", "http://localhost:5173")),
		ReadHeaderTimeout: p.duration("READ_HEADER_TIMEOUT", 10*time.Second),
		ReadTimeout:       p.duration("READ_TIMEOUT", 15*time.Second),
		WriteTimeout:      p.duration("WRITE_TIMEOUT", 30*time.Second),
		IdleTimeout:       p.duration("IDLE_TIMEOUT", 60*time.Second),
		ShutdownTimeout:   p.duration("SHUTDOWN_TIMEOUT", 10*time.Second),
		LogLevel:          logLevel,
		Database: DatabaseConfig{
			DSN:             p.str("DB_DSN", p.str("DATABASE_URL", "")),
			Path:            p.str("DB_PATH", "./data/ngkos.db"),
			RemoteURL:       p.str("TURSO_DATABASE_URL", p.str("DB_REMOTE_URL", "")),
			AuthToken:       p.str("TURSO_AUTH_TOKEN", p.str("DB_AUTH_TOKEN", "")),
			SyncEnabled:     p.bool("DB_SYNC_ENABLED", false),
			MaxOpenConns:    p.intMin("DB_MAX_OPEN_CONNS", 1, 1),
			MaxIdleConns:    p.intMin("DB_MAX_IDLE_CONNS", 1, 0),
			ConnMaxLifetime: p.duration("DB_CONN_MAX_LIFETIME", 5*time.Minute),
			PingTimeout:     p.duration("DB_PING_TIMEOUT", 5*time.Second),
			AutoMigrate:     p.bool("DB_AUTO_MIGRATE", true),
		},
	}
	if p.err != nil {
		return nil, p.err
	}
	return cfg, nil
}

// Addr returns the TCP listen address in ":port" form.
func (c *Config) Addr() string {
	return ":" + c.Port
}

type envParser struct {
	err error
}

func (p *envParser) str(key, fallback string) string {
	if v := strings.TrimSpace(os.Getenv(key)); v != "" {
		return v
	}
	return fallback
}

func (p *envParser) intMin(key string, fallback, minVal int) int {
	if p.err != nil {
		return 0
	}
	raw := strings.TrimSpace(os.Getenv(key))
	if raw == "" {
		return fallback
	}
	v, err := strconv.Atoi(raw)
	if err != nil {
		p.err = fmt.Errorf("%s must be an integer: %w", key, err)
		return 0
	}
	if v < minVal {
		if minVal == 1 {
			p.err = fmt.Errorf("%s must be greater than 0, got %d", key, v)
		} else {
			p.err = fmt.Errorf("%s must be >= %d, got %d", key, minVal, v)
		}
		return 0
	}
	return v
}

func (p *envParser) bool(key string, fallback bool) bool {
	if p.err != nil {
		return false
	}
	raw := strings.TrimSpace(os.Getenv(key))
	if raw == "" {
		return fallback
	}
	v, err := strconv.ParseBool(raw)
	if err != nil {
		p.err = fmt.Errorf("%s must be a boolean: %w", key, err)
		return false
	}
	return v
}

func (p *envParser) duration(key string, fallback time.Duration) time.Duration {
	if p.err != nil {
		return 0
	}
	raw := strings.TrimSpace(os.Getenv(key))
	if raw == "" {
		return fallback
	}
	d, err := time.ParseDuration(raw)
	if err != nil || d <= 0 {
		p.err = fmt.Errorf("%s must be a positive duration (e.g. 10s), got %q", key, raw)
		return 0
	}
	return d
}

func validatePort(key, port string) error {
	portNum, err := strconv.Atoi(port)
	if err != nil || portNum < 1 || portNum > 65535 {
		return fmt.Errorf("%s must be a valid TCP port (1-65535), got %q", key, port)
	}
	return nil
}

func parseLogLevel(raw string) (slog.Level, error) {
	switch strings.ToLower(strings.TrimSpace(raw)) {
	case "debug":
		return slog.LevelDebug, nil
	case "info", "":
		return slog.LevelInfo, nil
	case "warn", "warning":
		return slog.LevelWarn, nil
	case "error":
		return slog.LevelError, nil
	default:
		return 0, fmt.Errorf("LOG_LEVEL must be one of debug, info, warn, error; got %q", raw)
	}
}

func splitCSV(raw string) []string {
	parts := strings.Split(raw, ",")
	out := make([]string, 0, len(parts))
	for _, p := range parts {
		if trimmed := strings.TrimSpace(p); trimmed != "" {
			out = append(out, trimmed)
		}
	}
	return out
}

// loadDotEnv parses KEY=VALUE lines from path without overwriting existing env vars.
func loadDotEnv(path string) error {
	f, err := os.Open(path)
	if err != nil {
		if os.IsNotExist(err) {
			return nil
		}
		return err
	}
	defer f.Close()

	sc := bufio.NewScanner(f)
	sc.Buffer(make([]byte, 64*1024), 64*1024)
	for sc.Scan() {
		line := strings.TrimSpace(sc.Text())
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		k, v, ok := strings.Cut(line, "=")
		if !ok {
			continue
		}
		k = strings.TrimSpace(k)
		if k == "" {
			continue
		}
		v = strings.Trim(strings.TrimSpace(v), `"'`)
		if _, exists := os.LookupEnv(k); !exists {
			if err := os.Setenv(k, v); err != nil {
				return err
			}
		}
	}
	return sc.Err()
}
