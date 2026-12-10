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

// Supported canonical database driver names for DB_DRIVER.
const (
	DBDriverSQLite   = "sqlite"
	DBDriverTurso    = "turso"
	DBDriverPostgres = "postgres"
	DBDriverMySQL    = "mysql"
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

// DatabaseConfig configures the relational database backend (sqlite, turso, postgres, or mysql).
type DatabaseConfig struct {
	Driver          string
	DSN             string
	Path            string
	RemoteURL       string
	AuthToken       string
	Host            string
	Port            string
	User            string
	Password        string
	Name            string
	SSLMode         string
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

	schemaVersion, err := getInt("SCHEMA_VERSION", 2)
	if err != nil {
		return nil, err
	}
	if schemaVersion <= 0 {
		return nil, fmt.Errorf("SCHEMA_VERSION must be greater than 0, got %d", schemaVersion)
	}

	port := getEnv("PORT", "8000")
	if err := validatePort("PORT", port); err != nil {
		return nil, err
	}

	readHeaderTimeout, err := getDuration("READ_HEADER_TIMEOUT", 10*time.Second)
	if err != nil {
		return nil, err
	}
	readTimeout, err := getDuration("READ_TIMEOUT", 15*time.Second)
	if err != nil {
		return nil, err
	}
	writeTimeout, err := getDuration("WRITE_TIMEOUT", 30*time.Second)
	if err != nil {
		return nil, err
	}
	idleTimeout, err := getDuration("IDLE_TIMEOUT", 60*time.Second)
	if err != nil {
		return nil, err
	}
	shutdownTimeout, err := getDuration("SHUTDOWN_TIMEOUT", 10*time.Second)
	if err != nil {
		return nil, err
	}

	logLevel, err := parseLogLevel(getEnv("LOG_LEVEL", "info"))
	if err != nil {
		return nil, err
	}

	dbCfg, err := loadDatabaseConfig()
	if err != nil {
		return nil, err
	}

	return &Config{
		Env:               getEnv("ENV", "development"),
		Port:              port,
		APIVersion:        getEnv("API_VERSION", "1.0.0"),
		SchemaVersion:     schemaVersion,
		AllowedOrigins:    splitCSV(getEnv("ALLOWED_ORIGINS", "http://localhost:5173")),
		ReadHeaderTimeout: readHeaderTimeout,
		ReadTimeout:       readTimeout,
		WriteTimeout:      writeTimeout,
		IdleTimeout:       idleTimeout,
		ShutdownTimeout:   shutdownTimeout,
		LogLevel:          logLevel,
		Database:          dbCfg,
	}, nil
}

// Addr returns the TCP listen address in ":port" form.
func (c *Config) Addr() string {
	return ":" + c.Port
}

func loadDatabaseConfig() (DatabaseConfig, error) {
	driver, err := NormalizeDBDriver(getEnv("DB_DRIVER", DBDriverSQLite))
	if err != nil {
		return DatabaseConfig{}, err
	}

	defaultPort := ""
	defaultUser := ""
	defaultMaxOpen := 25
	defaultMaxIdle := 5

	switch driver {
	case DBDriverSQLite, DBDriverTurso:
		defaultMaxOpen = 1
		defaultMaxIdle = 1
	case DBDriverPostgres:
		defaultPort = "5432"
		defaultUser = "postgres"
	case DBDriverMySQL:
		defaultPort = "3306"
		defaultUser = "root"
	}

	dbPort := getEnv("DB_PORT", defaultPort)
	if dbPort != "" {
		if err := validatePort("DB_PORT", dbPort); err != nil {
			return DatabaseConfig{}, err
		}
	}

	maxOpen, err := getInt("DB_MAX_OPEN_CONNS", defaultMaxOpen)
	if err != nil {
		return DatabaseConfig{}, err
	}
	if maxOpen <= 0 {
		return DatabaseConfig{}, fmt.Errorf("DB_MAX_OPEN_CONNS must be greater than 0, got %d", maxOpen)
	}

	maxIdle, err := getInt("DB_MAX_IDLE_CONNS", defaultMaxIdle)
	if err != nil {
		return DatabaseConfig{}, err
	}
	if maxIdle < 0 {
		return DatabaseConfig{}, fmt.Errorf("DB_MAX_IDLE_CONNS must be >= 0, got %d", maxIdle)
	}

	connMaxLifetime, err := getDuration("DB_CONN_MAX_LIFETIME", 5*time.Minute)
	if err != nil {
		return DatabaseConfig{}, err
	}
	pingTimeout, err := getDuration("DB_PING_TIMEOUT", 5*time.Second)
	if err != nil {
		return DatabaseConfig{}, err
	}
	autoMigrate, err := getBool("DB_AUTO_MIGRATE", true)
	if err != nil {
		return DatabaseConfig{}, err
	}

	dsn := getEnv("DB_DSN", getEnv("DATABASE_URL", ""))
	remoteURL := getEnv("TURSO_DATABASE_URL", getEnv("DB_REMOTE_URL", ""))
	authToken := getEnv("TURSO_AUTH_TOKEN", getEnv("DB_AUTH_TOKEN", ""))

	return DatabaseConfig{
		Driver:          driver,
		DSN:             dsn,
		Path:            getEnv("DB_PATH", "./data/ngkos.db"),
		RemoteURL:       remoteURL,
		AuthToken:       authToken,
		Host:            getEnv("DB_HOST", "localhost"),
		Port:            dbPort,
		User:            getEnv("DB_USER", defaultUser),
		Password:        os.Getenv("DB_PASSWORD"),
		Name:            getEnv("DB_NAME", "ngkos"),
		SSLMode:         getEnv("DB_SSLMODE", "disable"),
		MaxOpenConns:    maxOpen,
		MaxIdleConns:    maxIdle,
		ConnMaxLifetime: connMaxLifetime,
		PingTimeout:     pingTimeout,
		AutoMigrate:     autoMigrate,
	}, nil
}

// NormalizeDBDriver normalizes a configured driver string or alias to a canonical DB_DRIVER value.
func NormalizeDBDriver(raw string) (string, error) {
	switch strings.ToLower(strings.TrimSpace(raw)) {
	case "", DBDriverSQLite, "sqlite3":
		return DBDriverSQLite, nil
	case DBDriverTurso, "libsql":
		return DBDriverTurso, nil
	case DBDriverPostgres, "postgresql", "pg", "pgx":
		return DBDriverPostgres, nil
	case DBDriverMySQL:
		return DBDriverMySQL, nil
	default:
		return "", fmt.Errorf("DB_DRIVER must be one of sqlite, turso, postgres, mysql; got %q", raw)
	}
}

func validatePort(key, port string) error {
	portNum, err := strconv.Atoi(port)
	if err != nil || portNum < 1 || portNum > 65535 {
		return fmt.Errorf("%s must be a valid TCP port (1-65535), got %q", key, port)
	}
	return nil
}

func getEnv(key, fallback string) string {
	if v := strings.TrimSpace(os.Getenv(key)); v != "" {
		return v
	}
	return fallback
}

func getInt(key string, fallback int) (int, error) {
	raw := strings.TrimSpace(os.Getenv(key))
	if raw == "" {
		return fallback, nil
	}
	v, err := strconv.Atoi(raw)
	if err != nil {
		return 0, fmt.Errorf("%s must be an integer: %w", key, err)
	}
	return v, nil
}

func getBool(key string, fallback bool) (bool, error) {
	raw := strings.TrimSpace(os.Getenv(key))
	if raw == "" {
		return fallback, nil
	}
	v, err := strconv.ParseBool(raw)
	if err != nil {
		return false, fmt.Errorf("%s must be a boolean: %w", key, err)
	}
	return v, nil
}

func getDuration(key string, fallback time.Duration) (time.Duration, error) {
	raw := strings.TrimSpace(os.Getenv(key))
	if raw == "" {
		return fallback, nil
	}
	d, err := time.ParseDuration(raw)
	if err != nil || d <= 0 {
		return 0, fmt.Errorf("%s must be a positive duration (e.g. 10s), got %q", key, raw)
	}
	return d, nil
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
