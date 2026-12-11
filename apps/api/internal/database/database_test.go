package database

import (
	"context"
	"path/filepath"
	"testing"
	"time"

	"ngkos/api/internal/config"
)

func TestBuildDSN(t *testing.T) {
	if got := BuildDSN(config.DatabaseConfig{}); got != "./data/ngkos.db" {
		t.Fatalf("default DSN = %q, want ./data/ngkos.db", got)
	}
	if got := BuildDSN(config.DatabaseConfig{Path: "./data/test.db"}); got != "./data/test.db" {
		t.Fatalf("path DSN = %q, want ./data/test.db", got)
	}
	if got := BuildDSN(config.DatabaseConfig{DSN: "file::memory:?cache=shared", Path: "ignored.db"}); got != "file::memory:?cache=shared" {
		t.Fatalf("explicit DSN = %q, want file::memory:?cache=shared", got)
	}
}

func TestOpenTursoLocal(t *testing.T) {
	ctx := context.Background()

	t.Run("in-memory", func(t *testing.T) {
		db, err := Open(ctx, config.DatabaseConfig{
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

		tdb, ok := db.(*TursoDB)
		if !ok {
			t.Fatalf("expected *TursoDB, got %T", db)
		}
		if tdb.HasSync() {
			t.Fatal("expected HasSync() to be false when RemoteURL is empty")
		}
		if pulled, err := tdb.Pull(ctx); err != nil || pulled {
			t.Fatalf("Pull() = (%v, %v), want (false, nil)", pulled, err)
		}
		if err := tdb.Push(ctx); err != nil {
			t.Fatalf("Push() error: %v", err)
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

	t.Run("sync disabled ignores remote url", func(t *testing.T) {
		db, err := Open(ctx, config.DatabaseConfig{
			Path:            ":memory:",
			RemoteURL:       "libsql://ngkos-demo.turso.io",
			AuthToken:       "tok_123",
			SyncEnabled:     false,
			MaxOpenConns:    1,
			MaxIdleConns:    1,
			ConnMaxLifetime: time.Minute,
			PingTimeout:     5 * time.Second,
		})
		if err != nil {
			t.Fatalf("Open() error: %v", err)
		}
		defer db.Close()

		tdb, ok := db.(*TursoDB)
		if !ok {
			t.Fatalf("expected *TursoDB, got %T", db)
		}
		if tdb.HasSync() {
			t.Fatal("expected HasSync() to be false when SyncEnabled is false")
		}
	})
}
