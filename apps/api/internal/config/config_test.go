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
		"DB_DRIVER", "DB_DSN", "DATABASE_URL", "DB_PATH",
		"TURSO_DATABASE_URL", "DB_REMOTE_URL", "TURSO_AUTH_TOKEN", "DB_AUTH_TOKEN",
		"DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME", "DB_SSLMODE",
		"DB_MAX_OPEN_CONNS", "DB_MAX_IDLE_CONNS", "DB_CONN_MAX_LIFETIME", "DB_PING_TIMEOUT",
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
	if cfg.Database.Driver != "sqlite" {
		t.Fatalf("Database.Driver = %q, want sqlite", cfg.Database.Driver)
	}
	if cfg.Database.Path != "./data/ngkos.db" {
		t.Fatalf("Database.Path = %q, want ./data/ngkos.db", cfg.Database.Path)
	}
	if cfg.Database.MaxOpenConns != 1 || cfg.Database.MaxIdleConns != 1 {
		t.Fatalf("sqlite pool defaults = (%d, %d), want (1, 1)", cfg.Database.MaxOpenConns, cfg.Database.MaxIdleConns)
	}
}

func TestLoadFromDatabaseDrivers(t *testing.T) {
	t.Run("postgres defaults", func(t *testing.T) {
		clearConfigEnv(t)
		t.Setenv("DB_DRIVER", "postgresql")
		cfg, err := LoadFrom("")
		if err != nil {
			t.Fatalf("LoadFrom() error: %v", err)
		}
		if cfg.Database.Driver != "postgres" {
			t.Fatalf("Driver = %q, want postgres", cfg.Database.Driver)
		}
		if cfg.Database.Port != "5432" || cfg.Database.User != "postgres" {
			t.Fatalf("unexpected postgres defaults: %+v", cfg.Database)
		}
		if cfg.Database.MaxOpenConns != 25 {
			t.Fatalf("MaxOpenConns = %d, want 25", cfg.Database.MaxOpenConns)
		}
	})

	t.Run("turso defaults", func(t *testing.T) {
		clearConfigEnv(t)
		t.Setenv("DB_DRIVER", "turso")
		t.Setenv("TURSO_DATABASE_URL", "libsql://ngkos-demo.turso.io")
		t.Setenv("TURSO_AUTH_TOKEN", "tok_123")
		cfg, err := LoadFrom("")
		if err != nil {
			t.Fatalf("LoadFrom() error: %v", err)
		}
		if cfg.Database.Driver != "turso" {
			t.Fatalf("Driver = %q, want turso", cfg.Database.Driver)
		}
		if cfg.Database.RemoteURL != "libsql://ngkos-demo.turso.io" || cfg.Database.AuthToken != "tok_123" {
			t.Fatalf("unexpected turso sync config: %+v", cfg.Database)
		}
		if cfg.Database.MaxOpenConns != 1 || cfg.Database.MaxIdleConns != 1 {
			t.Fatalf("turso pool defaults = (%d, %d), want (1, 1)", cfg.Database.MaxOpenConns, cfg.Database.MaxIdleConns)
		}
	})

	t.Run("mysql defaults", func(t *testing.T) {
		clearConfigEnv(t)
		t.Setenv("DB_DRIVER", "mysql")
		cfg, err := LoadFrom("")
		if err != nil {
			t.Fatalf("LoadFrom() error: %v", err)
		}
		if cfg.Database.Driver != "mysql" {
			t.Fatalf("Driver = %q, want mysql", cfg.Database.Driver)
		}
		if cfg.Database.Port != "3306" || cfg.Database.User != "root" {
			t.Fatalf("unexpected mysql defaults: %+v", cfg.Database)
		}
	})
}

func TestLoadFromDotEnvAndOverride(t *testing.T) {
	clearConfigEnv(t)

	envFile := filepath.Join(t.TempDir(), ".env")
	content := "# comment\nPORT=9090\nLOG_LEVEL=debug\nALLOWED_ORIGINS=http://localhost:5173, http://localhost:3000\nDB_DRIVER=postgres\nDB_NAME=ngkos_dev\n"
	if err := os.WriteFile(envFile, []byte(content), 0o600); err != nil {
		t.Fatalf("WriteFile() error: %v", err)
	}

	// Unset keys set by clearConfigEnv so loadDotEnv can populate them, while ENV remains overridden.
	for _, k := range []string{"PORT", "LOG_LEVEL", "ALLOWED_ORIGINS", "DB_DRIVER", "DB_NAME"} {
		_ = os.Unsetenv(k)
	}
	t.Setenv("ENV", "staging")
	t.Cleanup(func() {
		for _, k := range []string{"PORT", "LOG_LEVEL", "ALLOWED_ORIGINS", "DB_DRIVER", "DB_NAME"} {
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
	if cfg.Database.Driver != "postgres" || cfg.Database.Name != "ngkos_dev" {
		t.Fatalf("unexpected Database config: %+v", cfg.Database)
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

	t.Run("unsupported db driver", func(t *testing.T) {
		clearConfigEnv(t)
		t.Setenv("DB_DRIVER", "mssql")
		if _, err := LoadFrom(""); err == nil {
			t.Fatal("expected error for unsupported DB_DRIVER")
		}
	})
}
