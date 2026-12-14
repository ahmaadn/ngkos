package database

import (
	"context"
	"database/sql"
	"fmt"
	"net/url"
	"os"
	"path/filepath"
	"strings"

	turso "turso.tech/database/tursogo"
	tursoserverless "turso.tech/database/tursogo-serverless"

	"ngkos/api/internal/config"
)

// TursoDB implements DB and Syncer on top of turso.tech/database/tursogo.
type TursoDB struct {
	sql    *sql.DB
	syncDB *turso.TursoSyncDb
}

var (
	_ DB     = (*TursoDB)(nil)
	_ Syncer = (*TursoDB)(nil)
)

func openTurso(ctx context.Context, cfg config.DatabaseConfig) (*TursoDB, error) {
	mode := strings.ToLower(strings.TrimSpace(cfg.Mode))
	if mode == "" {
		if cfg.SyncEnabled {
			mode = config.DBModeSync
		} else {
			mode = config.DBModeLocal
		}
	}

	var (
		sqlDB  *sql.DB
		syncDB *turso.TursoSyncDb
		err    error
	)

	remoteURL := strings.TrimSpace(cfg.RemoteURL)
	switch mode {
	case config.DBModeRemote:
		if remoteURL == "" {
			return nil, fmt.Errorf("DB_MODE=remote requires TURSO_DATABASE_URL")
		}
		connector := tursoserverless.NewConnector(remoteURL, strings.TrimSpace(cfg.AuthToken))
		sqlDB = sql.OpenDB(connector)
	case config.DBModeSync:
		if remoteURL == "" {
			return nil, fmt.Errorf("DB_MODE=sync requires TURSO_DATABASE_URL")
		}
		dsn := BuildDSN(cfg)
		if err := ensureDir(dsn); err != nil {
			return nil, fmt.Errorf("prepare turso directory: %w", err)
		}
		syncDB, err = turso.NewTursoSyncDb(ctx, turso.TursoSyncDbConfig{
			Path:      dsn,
			RemoteUrl: remoteURL,
			AuthToken: strings.TrimSpace(cfg.AuthToken),
		})
		if err != nil {
			return nil, fmt.Errorf("open turso sync database: %w", err)
		}
		sqlDB, err = syncDB.Connect(ctx)
		if err != nil {
			return nil, fmt.Errorf("connect turso sync database: %w", err)
		}
	case config.DBModeLocal:
		dsn := BuildDSN(cfg)
		if err := ensureDir(dsn); err != nil {
			return nil, fmt.Errorf("prepare turso directory: %w", err)
		}
		sqlDB, err = sql.Open("turso", dsn)
		if err != nil {
			return nil, fmt.Errorf("open turso database: %w", err)
		}
	default:
		return nil, fmt.Errorf("unsupported database mode %q", mode)
	}

	if cfg.MaxOpenConns > 0 {
		sqlDB.SetMaxOpenConns(cfg.MaxOpenConns)
	}
	if cfg.MaxIdleConns >= 0 {
		sqlDB.SetMaxIdleConns(cfg.MaxIdleConns)
	}
	if cfg.ConnMaxLifetime > 0 {
		sqlDB.SetConnMaxLifetime(cfg.ConnMaxLifetime)
	}

	if err := sqlDB.PingContext(ctx); err != nil {
		_ = sqlDB.Close()
		return nil, fmt.Errorf("ping turso database: %w", err)
	}

	return &TursoDB{sql: sqlDB, syncDB: syncDB}, nil
}

// SQL returns the underlying *sql.DB pool.
func (t *TursoDB) SQL() *sql.DB { return t.sql }

// Ping verifies database connectivity.
func (t *TursoDB) Ping(ctx context.Context) error { return t.sql.PingContext(ctx) }

// Close closes the underlying *sql.DB pool.
func (t *TursoDB) Close() error {
	if t == nil || t.sql == nil {
		return nil
	}
	return t.sql.Close()
}

// HasSync reports whether remote Turso synchronization is configured.
func (t *TursoDB) HasSync() bool { return t != nil && t.syncDB != nil }

// Pull fetches remote changes when sync is configured.
func (t *TursoDB) Pull(ctx context.Context) (bool, error) {
	if !t.HasSync() {
		return false, nil
	}
	return t.syncDB.Pull(ctx)
}

// Push uploads local changes when sync is configured.
func (t *TursoDB) Push(ctx context.Context) error {
	if !t.HasSync() {
		return nil
	}
	return t.syncDB.Push(ctx)
}

func ensureDir(dsn string) error {
	if isInMemory(dsn) {
		return nil
	}
	path, _, _ := strings.Cut(dsn, "?")
	if strings.HasPrefix(path, "file:") {
		u, err := url.Parse(path)
		if err != nil {
			return err
		}
		path = u.Path
		if path == "" {
			path = u.Opaque
		}
	}
	dir := filepath.Dir(path)
	if dir == "" || dir == "." {
		return nil
	}
	return os.MkdirAll(dir, 0o755)
}

func isInMemory(dsn string) bool {
	lower := strings.ToLower(strings.TrimSpace(dsn))
	return lower == ":memory:" || strings.Contains(lower, "mode=memory") || strings.HasPrefix(lower, "file::memory:")
}
