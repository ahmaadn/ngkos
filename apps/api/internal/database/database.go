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
	Pull(ctx context.Context) (bool, error)
	Push(ctx context.Context) error
}

// Open initializes a database connection from cfg and verifies connectivity.
func Open(ctx context.Context, cfg config.DatabaseConfig) (DB, error) {
	pingTimeout := cfg.PingTimeout
	if pingTimeout <= 0 {
		pingTimeout = 5 * time.Second
	}
	pingCtx, cancel := context.WithTimeout(ctx, pingTimeout)
	defer cancel()

	return openTurso(pingCtx, cfg)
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
