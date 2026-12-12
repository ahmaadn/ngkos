package database

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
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
		if _, active := ActiveSyncer(db); active {
			t.Fatal("expected ActiveSyncer() to be false when SyncEnabled is false")
		}
	})

	t.Run("sync enabled without remote url returns error", func(t *testing.T) {
		if _, err := Open(ctx, config.DatabaseConfig{
			Path:        ":memory:",
			SyncEnabled: true,
		}); err == nil {
			t.Fatal("expected error when SyncEnabled is true and RemoteURL is empty")
		}
	})

	t.Run("remote mode without remote url returns error", func(t *testing.T) {
		if _, err := Open(ctx, config.DatabaseConfig{
			Mode: config.DBModeRemote,
		}); err == nil {
			t.Fatal("expected error when Mode is remote and RemoteURL is empty")
		}
	})

	t.Run("remote mode connects via http without local file", func(t *testing.T) {
		srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if got := r.Header.Get("Authorization"); got != "Bearer tok_remote" {
				http.Error(w, "unauthorized", http.StatusUnauthorized)
				return
			}
			switch r.URL.Path {
			case "/v3/cursor":
				w.Header().Set("Content-Type", "application/x-ndjson")
				_, _ = w.Write([]byte("{\"baton\":\"b1\",\"base_url\":null}\n{\"type\":\"step_begin\",\"step\":0,\"cols\":[]}\n{\"type\":\"step_end\",\"affected_row_count\":0,\"last_insert_rowid\":null}\n{\"type\":\"autocommit\",\"is_autocommit\":true}\n"))
			case "/v3/pipeline":
				var req struct {
					Requests []struct {
						Type string `json:"type"`
					} `json:"requests"`
				}
				if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
					http.Error(w, err.Error(), http.StatusBadRequest)
					return
				}
				results := make([]map[string]any, 0, len(req.Requests))
				for _, item := range req.Requests {
					switch item.Type {
					case "get_autocommit":
						results = append(results, map[string]any{
							"type":     "ok",
							"response": map[string]any{"type": "get_autocommit", "is_autocommit": true},
						})
					case "close":
						results = append(results, map[string]any{
							"type":     "ok",
							"response": map[string]any{"type": "close"},
						})
					default:
						results = append(results, map[string]any{
							"type": "ok",
							"response": map[string]any{
								"type": "execute",
								"result": map[string]any{
									"cols":               []any{},
									"rows":               []any{},
									"affected_row_count": 0,
								},
							},
						})
					}
				}
				w.Header().Set("Content-Type", "application/json")
				_ = json.NewEncoder(w).Encode(map[string]any{
					"baton":    nil,
					"base_url": nil,
					"results":  results,
				})
			default:
				http.NotFound(w, r)
			}
		}))
		defer srv.Close()

		db, err := Open(ctx, config.DatabaseConfig{
			Mode:            config.DBModeRemote,
			RemoteURL:       srv.URL,
			AuthToken:       "tok_remote",
			MaxOpenConns:    1,
			MaxIdleConns:    1,
			ConnMaxLifetime: time.Minute,
			PingTimeout:     2 * time.Second,
		})
		if err != nil {
			t.Fatalf("Open() error: %v", err)
		}
		defer db.Close()

		if _, active := ActiveSyncer(db); active {
			t.Fatal("expected ActiveSyncer() to be false in remote mode")
		}
	})
}
