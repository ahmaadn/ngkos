// Package database manages SQL database connections and dialect metadata across SQLite, Turso, PostgreSQL, and MySQL.
package database

import (
	"context"
	"database/sql"
	"fmt"
	"net"
	"net/url"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"

	"github.com/go-sql-driver/mysql"
	_ "github.com/jackc/pgx/v5/stdlib"
	_ "modernc.org/sqlite"
	turso "turso.tech/database/tursogo"

	"ngkos/api/internal/config"
)

// Dialect identifies the active relational database backend.
type Dialect string

const (
	DialectSQLite   Dialect = config.DBDriverSQLite
	DialectTurso    Dialect = config.DBDriverTurso
	DialectPostgres Dialect = config.DBDriverPostgres
	DialectMySQL    Dialect = config.DBDriverMySQL
)

// ParseDialect normalizes a configured driver string to a supported Dialect.
func ParseDialect(raw string) (Dialect, error) {
	driver, err := config.NormalizeDBDriver(raw)
	if err != nil {
		return "", err
	}
	return Dialect(driver), nil
}

// DriverName returns the database/sql driver registration name for d.
func (d Dialect) DriverName() string {
	switch d {
	case DialectSQLite:
		return "sqlite"
	case DialectTurso:
		return "turso"
	case DialectPostgres:
		return "pgx"
	case DialectMySQL:
		return "mysql"
	default:
		return string(d)
	}
}

// IsSQLiteCompatible reports whether d uses SQLite SQL syntax and placeholders.
func (d Dialect) IsSQLiteCompatible() bool {
	return d == DialectSQLite || d == DialectTurso
}

// Placeholder returns the bind parameter placeholder at 1-based position n.
func (d Dialect) Placeholder(n int) string {
	if d == DialectPostgres {
		return "$" + strconv.Itoa(n)
	}
	return "?"
}

// DB wraps a *sql.DB connection pool together with its Dialect and optional Turso sync engine.
type DB struct {
	sql     *sql.DB
	dialect Dialect
	syncDB  *turso.TursoSyncDb
}

// Open initializes a database connection pool from cfg and verifies connectivity with Ping.
func Open(ctx context.Context, cfg config.DatabaseConfig) (*DB, error) {
	dialect, err := ParseDialect(cfg.Driver)
	if err != nil {
		return nil, err
	}

	dsn, err := BuildDSN(dialect, cfg)
	if err != nil {
		return nil, err
	}

	if dialect.IsSQLiteCompatible() {
		if err := ensureSQLiteDir(dsn); err != nil {
			return nil, fmt.Errorf("prepare %s directory: %w", dialect, err)
		}
	}

	pingTimeout := cfg.PingTimeout
	if pingTimeout <= 0 {
		pingTimeout = 5 * time.Second
	}
	pingCtx, cancel := context.WithTimeout(ctx, pingTimeout)
	defer cancel()

	var (
		sqlDB  *sql.DB
		syncDB *turso.TursoSyncDb
	)

	if dialect == DialectTurso && strings.TrimSpace(cfg.RemoteURL) != "" {
		syncDB, err = turso.NewTursoSyncDb(pingCtx, turso.TursoSyncDbConfig{
			Path:      dsn,
			RemoteUrl: strings.TrimSpace(cfg.RemoteURL),
			AuthToken: strings.TrimSpace(cfg.AuthToken),
		})
		if err != nil {
			return nil, fmt.Errorf("open turso sync database: %w", err)
		}
		sqlDB, err = syncDB.Connect(pingCtx)
		if err != nil {
			return nil, fmt.Errorf("connect turso sync database: %w", err)
		}
	} else {
		sqlDB, err = sql.Open(dialect.DriverName(), dsn)
		if err != nil {
			return nil, fmt.Errorf("open %s database: %w", dialect, err)
		}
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

	if err := sqlDB.PingContext(pingCtx); err != nil {
		_ = sqlDB.Close()
		return nil, fmt.Errorf("ping %s database: %w", dialect, err)
	}

	if dialect == DialectSQLite {
		if err := configureSQLite(pingCtx, sqlDB, dsn); err != nil {
			_ = sqlDB.Close()
			return nil, fmt.Errorf("configure sqlite pragmas: %w", err)
		}
	}

	return &DB{sql: sqlDB, dialect: dialect, syncDB: syncDB}, nil
}

// BuildDSN resolves the connection string for dialect using cfg.DSN or discrete connection fields.
func BuildDSN(dialect Dialect, cfg config.DatabaseConfig) (string, error) {
	if dsn := strings.TrimSpace(cfg.DSN); dsn != "" {
		return dsn, nil
	}

	switch dialect {
	case DialectSQLite, DialectTurso:
		path := strings.TrimSpace(cfg.Path)
		if path == "" {
			path = "./data/ngkos.db"
		}
		return path, nil

	case DialectPostgres:
		host := fallbackString(cfg.Host, "localhost")
		port := fallbackString(cfg.Port, "5432")
		user := fallbackString(cfg.User, "postgres")
		name := fallbackString(cfg.Name, "ngkos")
		sslMode := fallbackString(cfg.SSLMode, "disable")

		u := &url.URL{
			Scheme: "postgres",
			Host:   net.JoinHostPort(host, port),
			Path:   "/" + name,
		}
		if cfg.Password != "" {
			u.User = url.UserPassword(user, cfg.Password)
		} else {
			u.User = url.User(user)
		}
		q := url.Values{}
		q.Set("sslmode", sslMode)
		u.RawQuery = q.Encode()
		return u.String(), nil

	case DialectMySQL:
		host := fallbackString(cfg.Host, "localhost")
		port := fallbackString(cfg.Port, "3306")
		user := fallbackString(cfg.User, "root")
		name := fallbackString(cfg.Name, "ngkos")

		mc := mysql.NewConfig()
		mc.User = user
		mc.Passwd = cfg.Password
		mc.Net = "tcp"
		mc.Addr = net.JoinHostPort(host, port)
		mc.DBName = name
		mc.ParseTime = true
		mc.Loc = time.Local
		mc.Params = map[string]string{
			"charset": "utf8mb4",
		}
		return mc.FormatDSN(), nil

	default:
		return "", fmt.Errorf("unsupported database dialect %q", dialect)
	}
}

// Dialect returns the configured database dialect.
func (db *DB) Dialect() Dialect {
	return db.dialect
}

// SQL returns the underlying *sql.DB pool.
func (db *DB) SQL() *sql.DB {
	return db.sql
}

// Sync returns the Turso sync handle when configured with TURSO_DATABASE_URL, or nil otherwise.
func (db *DB) Sync() *turso.TursoSyncDb {
	return db.syncDB
}

// Ping verifies database connectivity.
func (db *DB) Ping(ctx context.Context) error {
	return db.sql.PingContext(ctx)
}

// Close closes the underlying *sql.DB pool.
func (db *DB) Close() error {
	if db == nil || db.sql == nil {
		return nil
	}
	return db.sql.Close()
}

func ensureSQLiteDir(dsn string) error {
	if isInMemorySQLite(dsn) {
		return nil
	}
	path := dsn
	if qIdx := strings.IndexByte(path, '?'); qIdx >= 0 {
		path = path[:qIdx]
	}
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

func configureSQLite(ctx context.Context, sqlDB *sql.DB, dsn string) error {
	pragmas := []string{
		"PRAGMA foreign_keys = ON;",
		"PRAGMA busy_timeout = 5000;",
	}
	if !isInMemorySQLite(dsn) {
		pragmas = append(pragmas, "PRAGMA journal_mode = WAL;")
	}
	for _, stmt := range pragmas {
		if _, err := sqlDB.ExecContext(ctx, stmt); err != nil {
			return fmt.Errorf("%s: %w", stmt, err)
		}
	}
	return nil
}

func isInMemorySQLite(dsn string) bool {
	lower := strings.ToLower(strings.TrimSpace(dsn))
	return lower == ":memory:" || strings.Contains(lower, "mode=memory") || strings.HasPrefix(lower, "file::memory:")
}

func fallbackString(v, def string) string {
	if trimmed := strings.TrimSpace(v); trimmed != "" {
		return trimmed
	}
	return def
}
