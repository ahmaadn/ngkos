// Package database defines the database connection contract and opens Turso connections.
package database

import (
	"context"
	"database/sql"
	"strings"
	"time"

	"ngkos/api/internal/config"
)

// DB defines the common contract for an open SQL database connection.
type DB interface {
	SQL() *sql.DB
	Ping(ctx context.Context) error
	Close() error
}

// Syncer is implemented by database backends that support remote synchronization.
type Syncer interface {
	HasSync() bool
	Pull(ctx context.Context) (bool, error)
	Push(ctx context.Context) error
}

// ActiveSyncer returns db as a Syncer when remote synchronization is enabled.
func ActiveSyncer(db DB) (Syncer, bool) {
	s, ok := db.(Syncer)
	if !ok || !s.HasSync() {
		return nil, false
	}
	return s, true
}

// Open initializes a database connection from cfg and verifies connectivity.
func Open(ctx context.Context, cfg config.DatabaseConfig) (DB, error) {
	timeout := cfg.PingTimeout
	if timeout <= 0 {
		timeout = 5 * time.Second
	}
	isRemote := strings.EqualFold(strings.TrimSpace(cfg.Mode), config.DBModeRemote)
	if (cfg.SyncEnabled || isRemote) && cfg.SyncTimeout > timeout {
		timeout = cfg.SyncTimeout
	}
	openCtx, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()

	return openTurso(openCtx, cfg)
}

// BuildDSN resolves the file path or connection string from cfg.
func BuildDSN(cfg config.DatabaseConfig) string {
	if dsn := strings.TrimSpace(cfg.DSN); dsn != "" {
		return dsn
	}
	if path := strings.TrimSpace(cfg.Path); path != "" {
		return path
	}
	return "./data/ngkos.db"
}
