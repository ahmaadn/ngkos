// Package sqlstore implements repository interfaces on top of database/sql for SQLite and Turso.
package sqlstore

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"strings"

	"github.com/pressly/goose/v3"
	turso "turso.tech/database/tursogo"

	"ngkos/api/internal/database"
	"ngkos/api/internal/repository"
	"ngkos/api/migrations"
)

// Store wraps database.DB with SQLite/Turso query and error helpers.
type Store struct {
	db database.DB
}

// New constructs a Store backed by db.
func New(db database.DB) *Store {
	return &Store{db: db}
}

// Migrate applies embedded Goose SQL migrations to db.
func Migrate(ctx context.Context, db database.DB) error {
	if _, err := migrations.Up(ctx, db.SQL(), goose.WithLogger(goose.NopLogger())); err != nil {
		return fmt.Errorf("run goose migrations: %w", err)
	}
	return nil
}

func (s *Store) insertID(ctx context.Context, query string, args ...any) (int64, error) {
	res, err := s.db.SQL().ExecContext(ctx, query, args...)
	if err != nil {
		return 0, mapDBError(err)
	}
	id, err := res.LastInsertId()
	if err != nil {
		return 0, fmt.Errorf("last insert id: %w", err)
	}
	return id, nil
}

func (s *Store) execAffected(ctx context.Context, query string, args ...any) error {
	res, err := s.db.SQL().ExecContext(ctx, query, args...)
	if err != nil {
		return mapDBError(err)
	}
	if n, _ := res.RowsAffected(); n == 0 {
		return repository.ErrNotFound
	}
	return nil
}

func mapDBError(err error) error {
	if err == nil {
		return nil
	}
	if errors.Is(err, sql.ErrNoRows) {
		return repository.ErrNotFound
	}

	msg := strings.ToLower(err.Error())
	if errors.Is(err, turso.ErrTursoConstraint) || strings.Contains(msg, "constraint") {
		if strings.Contains(msg, "foreign key") {
			return fmt.Errorf("%w: %v", repository.ErrForeignKey, err)
		}
		return fmt.Errorf("%w: %v", repository.ErrConflict, err)
	}

	return err
}
