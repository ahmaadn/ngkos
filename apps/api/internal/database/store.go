package database

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"strings"

	"github.com/pressly/goose/v3"
	turso "turso.tech/database/tursogo"
	tursoserverless "turso.tech/database/tursogo-serverless"

	"ngkos/api/migrations"
)

// Store wraps DB with SQLite/Turso query and error-mapping helpers.
type Store struct {
	db DB
}

// NewStore constructs a Store backed by db.
func NewStore(db DB) *Store {
	return &Store{db: db}
}

// SQL returns the underlying *sql.DB handle.
func (s *Store) SQL() *sql.DB {
	return s.db.SQL()
}

// Migrate applies embedded Goose SQL migrations to db.
func Migrate(ctx context.Context, db DB) error {
	_, err := MigrateCount(ctx, db)
	return err
}

// MigrateCount applies embedded Goose SQL migrations to db and returns the number applied.
func MigrateCount(ctx context.Context, db DB) (int, error) {
	results, err := migrations.Up(ctx, db.SQL(), goose.WithLogger(goose.NopLogger()))
	if err != nil {
		return 0, fmt.Errorf("run goose migrations: %w", err)
	}
	return len(results), nil
}

// InsertID executes an INSERT statement and returns the newly generated row ID.
func (s *Store) InsertID(ctx context.Context, query string, args ...any) (int64, error) {
	res, err := s.db.SQL().ExecContext(ctx, query, args...)
	if err != nil {
		return 0, MapDBError(err)
	}
	id, err := res.LastInsertId()
	if err != nil {
		return 0, fmt.Errorf("last insert id: %w", err)
	}
	return id, nil
}

// ExecAffected executes a statement and returns ErrNotFound if zero rows were affected.
func (s *Store) ExecAffected(ctx context.Context, query string, args ...any) error {
	res, err := s.db.SQL().ExecContext(ctx, query, args...)
	if err != nil {
		return MapDBError(err)
	}
	if n, _ := res.RowsAffected(); n == 0 {
		return ErrNotFound
	}
	return nil
}

// MapDBError translates SQL driver errors into domain-agnostic persistence errors.
func MapDBError(err error) error {
	if err == nil {
		return nil
	}
	if errors.Is(err, sql.ErrNoRows) {
		return ErrNotFound
	}

	msg := strings.ToLower(err.Error())
	var slErr *tursoserverless.Error
	isServerlessConstraint := errors.As(err, &slErr) && strings.HasPrefix(strings.ToUpper(slErr.Code), "SQLITE_CONSTRAINT")
	if errors.Is(err, turso.ErrTursoConstraint) || isServerlessConstraint || strings.Contains(msg, "constraint") {
		if strings.Contains(msg, "foreign key") {
			return fmt.Errorf("%w: %v", ErrForeignKey, err)
		}
		return fmt.Errorf("%w: %v", ErrConflict, err)
	}

	return err
}
