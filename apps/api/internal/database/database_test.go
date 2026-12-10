package database

import (
	"context"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"ngkos/api/internal/config"
)

func TestParseDialect(t *testing.T) {
	tests := []struct {
		in   string
		want Dialect
	}{
		{"", DialectSQLite},
		{"sqlite", DialectSQLite},
		{"sqlite3", DialectSQLite},
		{"turso", DialectTurso},
		{"libsql", DialectTurso},
		{"postgres", DialectPostgres},
		{"postgresql", DialectPostgres},
		{"pg", DialectPostgres},
		{"pgx", DialectPostgres},
		{"mysql", DialectMySQL},
	}

	for _, tt := range tests {
		got, err := ParseDialect(tt.in)
		if err != nil {
			t.Fatalf("ParseDialect(%q) unexpected error: %v", tt.in, err)
		}
		if got != tt.want {
			t.Fatalf("ParseDialect(%q) = %q, want %q", tt.in, got, tt.want)
		}
	}

	if _, err := ParseDialect("oracle"); err == nil {
		t.Fatal("expected error for unsupported dialect")
	}
}

func TestPlaceholder(t *testing.T) {
	if got := DialectPostgres.Placeholder(1); got != "$1" {
		t.Fatalf("postgres Placeholder(1) = %q, want $1", got)
	}
	if got := DialectSQLite.Placeholder(1); got != "?" {
		t.Fatalf("sqlite Placeholder(1) = %q, want ?", got)
	}
	if got := DialectMySQL.Placeholder(2); got != "?" {
		t.Fatalf("mysql Placeholder(2) = %q, want ?", got)
	}
	if got := DialectTurso.Placeholder(1); got != "?" {
		t.Fatalf("turso Placeholder(1) = %q, want ?", got)
	}
	if !DialectTurso.IsSQLiteCompatible() || !DialectSQLite.IsSQLiteCompatible() {
		t.Fatal("expected sqlite and turso to be SQLite-compatible")
	}
}

func TestBuildDSN(t *testing.T) {
	t.Run("sqlite path", func(t *testing.T) {
		dsn, err := BuildDSN(DialectSQLite, config.DatabaseConfig{Path: "./data/test.db"})
		if err != nil {
			t.Fatalf("BuildDSN() error: %v", err)
		}
		if dsn != "./data/test.db" {
			t.Fatalf("dsn = %q, want ./data/test.db", dsn)
		}
	})

	t.Run("postgres discrete fields", func(t *testing.T) {
		dsn, err := BuildDSN(DialectPostgres, config.DatabaseConfig{
			Host: "db.internal", Port: "5432", User: "ngkos", Password: "s3cret#pw", Name: "ngkos_prod", SSLMode: "require",
		})
		if err != nil {
			t.Fatalf("BuildDSN() error: %v", err)
		}
		if !strings.HasPrefix(dsn, "postgres://ngkos:s3cret%23pw@db.internal:5432/ngkos_prod?") || !strings.Contains(dsn, "sslmode=require") {
			t.Fatalf("unexpected postgres DSN: %q", dsn)
		}
	})

	t.Run("mysql discrete fields", func(t *testing.T) {
		dsn, err := BuildDSN(DialectMySQL, config.DatabaseConfig{
			Host: "127.0.0.1", Port: "3306", User: "ngkos", Password: "pw", Name: "ngkos",
		})
		if err != nil {
			t.Fatalf("BuildDSN() error: %v", err)
		}
		if !strings.Contains(dsn, "ngkos:pw@tcp(127.0.0.1:3306)/ngkos") || !strings.Contains(dsn, "parseTime=true") {
			t.Fatalf("unexpected mysql DSN: %q", dsn)
		}
	})

	t.Run("explicit DSN overrides discrete fields", func(t *testing.T) {
		want := "postgres://custom:pw@localhost:5432/other?sslmode=disable"
		dsn, err := BuildDSN(DialectPostgres, config.DatabaseConfig{DSN: want, Host: "ignored"})
		if err != nil {
			t.Fatalf("BuildDSN() error: %v", err)
		}
		if dsn != want {
			t.Fatalf("dsn = %q, want %q", dsn, want)
		}
	})
}

func TestOpenSQLiteFileAndMemory(t *testing.T) {
	ctx := context.Background()

	t.Run("in-memory", func(t *testing.T) {
		db, err := Open(ctx, config.DatabaseConfig{
			Driver:          "sqlite",
			Path:            ":memory:",
			MaxOpenConns:    1,
			MaxIdleConns:    1,
			ConnMaxLifetime: time.Minute,
			PingTimeout:     2 * time.Second,
		})
		if err != nil {
			t.Fatalf("Open() error: %v", err)
		}
		defer db.Close()

		if db.Dialect() != DialectSQLite {
			t.Fatalf("Dialect() = %q, want sqlite", db.Dialect())
		}
		var fk int
		if err := db.SQL().QueryRowContext(ctx, "PRAGMA foreign_keys;").Scan(&fk); err != nil {
			t.Fatalf("PRAGMA foreign_keys query failed: %v", err)
		}
		if fk != 1 {
			t.Fatalf("foreign_keys = %d, want 1", fk)
		}
	})

	t.Run("file creates parent dir", func(t *testing.T) {
		dbPath := filepath.Join(t.TempDir(), "nested", "ngkos.db")
		db, err := Open(ctx, config.DatabaseConfig{
			Driver:          "sqlite",
			Path:            dbPath,
			MaxOpenConns:    1,
			MaxIdleConns:    1,
			ConnMaxLifetime: time.Minute,
			PingTimeout:     2 * time.Second,
		})
		if err != nil {
			t.Fatalf("Open() error: %v", err)
		}
		defer db.Close()

		if err := db.Ping(ctx); err != nil {
			t.Fatalf("Ping() error: %v", err)
		}
	})
}

func TestOpenTursoLocal(t *testing.T) {
	ctx := context.Background()

	t.Run("in-memory", func(t *testing.T) {
		db, err := Open(ctx, config.DatabaseConfig{
			Driver:          "turso",
			Path:            ":memory:",
			MaxOpenConns:    1,
			MaxIdleConns:    1,
			ConnMaxLifetime: time.Minute,
			PingTimeout:     5 * time.Second,
		})
		if err != nil {
			t.Fatalf("Open() error: %v", err)
		}
		defer db.Close()

		if db.Dialect() != DialectTurso {
			t.Fatalf("Dialect() = %q, want turso", db.Dialect())
		}
		if db.Sync() != nil {
			t.Fatal("expected Sync() to be nil when RemoteURL is empty")
		}
		if _, err := db.SQL().ExecContext(ctx, "CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT); INSERT INTO t (name) VALUES ('ngkos');"); err != nil {
			t.Fatalf("ExecContext() error: %v", err)
		}
		var name string
		if err := db.SQL().QueryRowContext(ctx, "SELECT name FROM t WHERE id = 1").Scan(&name); err != nil {
			t.Fatalf("QueryRowContext() error: %v", err)
		}
		if name != "ngkos" {
			t.Fatalf("name = %q, want ngkos", name)
		}
	})

	t.Run("file creates parent dir", func(t *testing.T) {
		dbPath := filepath.Join(t.TempDir(), "turso-data", "ngkos.db")
		db, err := Open(ctx, config.DatabaseConfig{
			Driver:          "turso",
			Path:            dbPath,
			MaxOpenConns:    1,
			MaxIdleConns:    1,
			ConnMaxLifetime: time.Minute,
			PingTimeout:     5 * time.Second,
		})
		if err != nil {
			t.Fatalf("Open() error: %v", err)
		}
		defer db.Close()

		if err := db.Ping(ctx); err != nil {
			t.Fatalf("Ping() error: %v", err)
		}
	})
}
