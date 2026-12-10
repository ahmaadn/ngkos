// Package sqlstore implements repository interfaces on top of database/sql across SQLite, Turso, PostgreSQL, and MySQL.
package sqlstore

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"strconv"
	"strings"

	"github.com/go-sql-driver/mysql"
	"github.com/jackc/pgx/v5/pgconn"
	turso "turso.tech/database/tursogo"

	"ngkos/api/internal/database"
	"ngkos/api/internal/repository"
)

// Store wraps database.DB with dialect-aware query helpers.
type Store struct {
	db *database.DB
}

// New constructs a Store backed by db.
func New(db *database.DB) *Store {
	return &Store{db: db}
}

func (s *Store) dialect() database.Dialect {
	return s.db.Dialect()
}

func (s *Store) rebind(query string) string {
	return rebindQuery(s.dialect(), query)
}

func (s *Store) insertReturningID(ctx context.Context, query string, args ...any) (int64, error) {
	if s.dialect() == database.DialectPostgres {
		var id int64
		err := s.db.SQL().QueryRowContext(ctx, s.rebind(query+" RETURNING id"), args...).Scan(&id)
		if err != nil {
			return 0, mapDBError(err)
		}
		return id, nil
	}

	res, err := s.db.SQL().ExecContext(ctx, s.rebind(query), args...)
	if err != nil {
		return 0, mapDBError(err)
	}
	id, err := res.LastInsertId()
	if err != nil {
		return 0, fmt.Errorf("last insert id: %w", err)
	}
	return id, nil
}

// rebindQuery converts '?' bind placeholders to '$1, $2, ...' for PostgreSQL while skipping quoted literals.
func rebindQuery(dialect database.Dialect, query string) string {
	if dialect != database.DialectPostgres {
		return query
	}

	var b strings.Builder
	b.Grow(len(query) + 16)
	inSingleQuote := false
	param := 1

	for i := 0; i < len(query); i++ {
		ch := query[i]
		if ch == '\'' {
			if inSingleQuote && i+1 < len(query) && query[i+1] == '\'' {
				b.WriteByte(ch)
				b.WriteByte(query[i+1])
				i++
				continue
			}
			inSingleQuote = !inSingleQuote
			b.WriteByte(ch)
			continue
		}
		if ch == '?' && !inSingleQuote {
			b.WriteByte('$')
			b.WriteString(strconv.Itoa(param))
			param++
			continue
		}
		b.WriteByte(ch)
	}
	return b.String()
}

func mapDBError(err error) error {
	if err == nil {
		return nil
	}
	if errors.Is(err, sql.ErrNoRows) {
		return repository.ErrNotFound
	}

	var pgErr *pgconn.PgError
	if errors.As(err, &pgErr) {
		switch pgErr.Code {
		case "23505":
			return fmt.Errorf("%w: %s", repository.ErrConflict, pgErr.Message)
		case "23503":
			return fmt.Errorf("%w: %s", repository.ErrForeignKey, pgErr.Message)
		}
	}

	var myErr *mysql.MySQLError
	if errors.As(err, &myErr) {
		switch myErr.Number {
		case 1062:
			return fmt.Errorf("%w: %s", repository.ErrConflict, myErr.Message)
		case 1451, 1452:
			return fmt.Errorf("%w: %s", repository.ErrForeignKey, myErr.Message)
		}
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
