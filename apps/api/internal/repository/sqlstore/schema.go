package sqlstore

import (
	"context"
	"fmt"
	"strings"

	"github.com/pressly/goose/v3"

	"ngkos/api/internal/database"
	"ngkos/api/migrations"
)

type ddlTokens struct {
	pk   string
	bool string
	tVal string
	str  string
}

func tokensForDialect(d database.Dialect) ddlTokens {
	switch d {
	case database.DialectPostgres:
		return ddlTokens{
			pk:   "BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY",
			bool: "BOOLEAN",
			tVal: "TRUE",
			str:  "TEXT",
		}
	case database.DialectMySQL:
		return ddlTokens{
			pk:   "BIGINT AUTO_INCREMENT PRIMARY KEY",
			bool: "TINYINT(1)",
			tVal: "1",
			str:  "VARCHAR(255)",
		}
	default: // sqlite & turso
		return ddlTokens{
			pk:   "INTEGER PRIMARY KEY AUTOINCREMENT",
			bool: "INTEGER",
			tVal: "1",
			str:  "TEXT",
		}
	}
}

// Migrate applies embedded Goose migrations for SQLite/Turso, or dialect DDL for PostgreSQL/MySQL.
func Migrate(ctx context.Context, db *database.DB) error {
	if db.Dialect().IsSQLiteCompatible() {
		if _, err := migrations.Up(ctx, db.SQL(), goose.WithLogger(goose.NopLogger())); err != nil {
			return fmt.Errorf("run goose migrations: %w", err)
		}
		return nil
	}

	for _, stmt := range schemaStatements(db.Dialect()) {
		if _, err := db.SQL().ExecContext(ctx, stmt); err != nil {
			return fmt.Errorf("execute migration statement: %w\nSQL: %s", err, stmt)
		}
	}
	return nil
}

func schemaStatements(d database.Dialect) []string {
	t := tokensForDialect(d)
	r := strings.NewReplacer(
		"{{PK}}", t.pk,
		"{{BOOL}}", t.bool,
		"{{TRUE}}", t.tVal,
		"{{STR}}", t.str,
	)

	raw := []string{
		`CREATE TABLE IF NOT EXISTS categories (
			id {{PK}},
			name {{STR}} NOT NULL,
			type {{STR}} NOT NULL CHECK (type IN ('income', 'expense')),
			is_active {{BOOL}} NOT NULL DEFAULT {{TRUE}},
			UNIQUE(name, type)
		)`,
	}

	out := make([]string, len(raw))
	for i, stmt := range raw {
		out[i] = r.Replace(stmt)
	}
	return out
}
