// Package migrations embeds and runs Goose SQL migrations for Turso and SQLite.
package migrations

import (
	"context"
	"database/sql"
	"embed"
	"fmt"

	"github.com/pressly/goose/v3"
)

// FS holds the embedded Goose SQL migration files.
//
//go:embed *.sql
var FS embed.FS

// SeedSQL holds the default accounts and categories seed statements.
//
//go:embed seeds/seed.sql
var SeedSQL string

// NewProvider constructs a Goose migration provider configured for SQLite/Turso.
func NewProvider(db *sql.DB, opts ...goose.ProviderOption) (*goose.Provider, error) {
	if db == nil {
		return nil, fmt.Errorf("database handle must not be nil")
	}
	return goose.NewProvider(goose.DialectSQLite3, db, FS, opts...)
}

// Up applies all pending Goose migrations.
func Up(ctx context.Context, db *sql.DB, opts ...goose.ProviderOption) ([]*goose.MigrationResult, error) {
	p, err := NewProvider(db, opts...)
	if err != nil {
		return nil, err
	}
	return p.Up(ctx)
}

// Down rolls back the most recently applied Goose migration.
func Down(ctx context.Context, db *sql.DB, opts ...goose.ProviderOption) (*goose.MigrationResult, error) {
	p, err := NewProvider(db, opts...)
	if err != nil {
		return nil, err
	}
	return p.Down(ctx)
}

// DownTo rolls back Goose migrations down to targetVersion.
func DownTo(ctx context.Context, db *sql.DB, targetVersion int64, opts ...goose.ProviderOption) ([]*goose.MigrationResult, error) {
	p, err := NewProvider(db, opts...)
	if err != nil {
		return nil, err
	}
	return p.DownTo(ctx, targetVersion)
}

// Status returns the status of all known Goose migrations.
func Status(ctx context.Context, db *sql.DB, opts ...goose.ProviderOption) ([]*goose.MigrationStatus, error) {
	p, err := NewProvider(db, opts...)
	if err != nil {
		return nil, err
	}
	return p.Status(ctx)
}

// Version returns the current applied Goose schema version.
func Version(ctx context.Context, db *sql.DB, opts ...goose.ProviderOption) (int64, error) {
	p, err := NewProvider(db, opts...)
	if err != nil {
		return 0, err
	}
	return p.GetDBVersion(ctx)
}

// Seed applies the default accounts and categories idempotently.
func Seed(ctx context.Context, db *sql.DB) error {
	if db == nil {
		return fmt.Errorf("database handle must not be nil")
	}
	tx, err := db.BeginTx(ctx, nil)
	if err != nil {
		return fmt.Errorf("begin seed transaction: %w", err)
	}
	if _, err := tx.ExecContext(ctx, SeedSQL); err != nil {
		_ = tx.Rollback()
		return fmt.Errorf("execute seed sql: %w", err)
	}
	if err := tx.Commit(); err != nil {
		return fmt.Errorf("commit seed transaction: %w", err)
	}
	return nil
}
