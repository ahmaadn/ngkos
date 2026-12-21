"""SQLite connection management, schema initialization, migrations, and backups."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path

from ngkos_cli import config
from ngkos_cli.exceptions import DatabaseError, DatabaseVersionError
from ngkos_cli.storage.sqlite import schema

__all__ = (
    "SqliteConnectionManager",
    "resolve_db_path",
)


def resolve_db_path(db_path: Path | str | None = None) -> Path:
    """Resolve database location by priority: explicit arg -> env var -> config default."""
    if db_path is not None:
        raw = str(db_path).strip()
        if raw == ":memory:":
            return Path(":memory:")
        target = Path(raw).expanduser().resolve()
    elif env_path := os.getenv(config.ENV_DB_PATH):
        if env_path.strip() == ":memory:":
            return Path(":memory:")
        target = Path(env_path.strip()).expanduser().resolve()
    else:
        target = config.get_default_db_path().expanduser().resolve()

    target.parent.mkdir(parents=True, exist_ok=True)
    return target


class SqliteConnectionManager:
    """Manages SQLite connections, PRAGMA tuning, migrations, and backups."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self._db_path = resolve_db_path(db_path)
        self._is_memory = str(self._db_path) == ":memory:"
        self._memory_conn: sqlite3.Connection | None = None
        if self._is_memory:
            self._memory_conn = self._open_connection(":memory:")
        self.initialize()

    @property
    def db_path(self) -> Path:
        """Return the resolved path for the database."""
        return self._db_path

    def _open_connection(self, target: str | Path) -> sqlite3.Connection:
        conn = sqlite3.connect(target)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA temp_store = MEMORY;")
        conn.execute("PRAGMA cache_size = -8000;")
        if not self._is_memory:
            conn.execute("PRAGMA synchronous = NORMAL;")
        return conn

    def close(self) -> None:
        """Close persistent in-memory database connection if present."""
        if self._memory_conn is not None:
            self._memory_conn.close()
            self._memory_conn = None

    @contextmanager
    def connection(self, foreign_keys: bool = True) -> Iterator[sqlite3.Connection]:
        """Provide a transactional SQLite connection."""
        if self._is_memory:
            if self._memory_conn is None:
                self._memory_conn = self._open_connection(":memory:")
            conn = self._memory_conn
        else:
            conn = self._open_connection(self._db_path)

        conn.execute(f"PRAGMA foreign_keys = {'ON' if foreign_keys else 'OFF'};")
        try:
            yield conn
            if conn.in_transaction:
                conn.commit()
        except Exception:
            if conn.in_transaction:
                conn.rollback()
            raise
        finally:
            if not self._is_memory:
                conn.close()

    def initialize(self) -> None:
        """Run automatic schema migrations and legacy upgrades up to DB_SCHEMA_VERSION."""
        with self.connection(foreign_keys=False) as conn:
            if not self._is_memory:
                conn.execute("PRAGMA journal_mode = WAL;")

            current_version = int(conn.execute("PRAGMA user_version;").fetchone()[0])
            existing_tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table';"
                ).fetchall()
            }

            if current_version > config.DB_SCHEMA_VERSION:
                raise DatabaseVersionError(
                    f"Database version (v{current_version}) is newer than this app "
                    f"(v{config.DB_SCHEMA_VERSION}). Please update ngkos first."
                )

            initial_version = current_version
            backed_up = False
            is_legacy_v1 = (
                current_version == 1
                and "transaksi" in existing_tables
                and "transactions" not in existing_tables
            )

            if is_legacy_v1:
                if not self._is_memory:
                    self._backup_database(conn, current_version)
                    backed_up = True
                self._apply_migration(conn, 1)
                self._apply_seed(conn)
                conn.execute("BEGIN IMMEDIATE;")
                try:
                    schema.migrate_legacy_v1(conn)
                    conn.execute("COMMIT;")
                except Exception:
                    if conn.in_transaction:
                        conn.execute("ROLLBACK;")
                    raise
                current_version = 1

            if current_version < config.DB_SCHEMA_VERSION:
                target_versions = range(current_version + 1, config.DB_SCHEMA_VERSION + 1)
                for version in target_versions:
                    if version not in schema.MIGRATIONS:
                        raise DatabaseError(
                            f"Migration step v{version} not found in schema.MIGRATIONS."
                        )

                if current_version > 0 and not self._is_memory and not backed_up:
                    self._backup_database(conn, current_version)

                for version in target_versions:
                    self._apply_migration(conn, version)
                    if version == 1 and initial_version == 0 and schema.SEED_SQL.strip():
                        self._apply_seed(conn)

        with self.connection(foreign_keys=True) as conn:
            fk_errors = conn.execute("PRAGMA foreign_key_check;").fetchall()
            if fk_errors:
                raise DatabaseError(
                    f"Foreign key integrity check failed after migration: {fk_errors}"
                )

    def reset_all_data(self) -> None:
        """Delete all records across all tables without re-seeding."""
        with self.connection(foreign_keys=True) as conn:
            has_seq = (
                conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'sqlite_sequence'"
                ).fetchone()
                is not None
            )
            seq_sql = "DELETE FROM sqlite_sequence;" if has_seq else ""
            conn.executescript(
                f"""
                BEGIN IMMEDIATE;
                DELETE FROM plan_links;
                DELETE FROM plans;
                DELETE FROM plan_groups;
                DELETE FROM track_categories;
                DELETE FROM tracks;
                DELETE FROM transactions;
                DELETE FROM budgets;
                DELETE FROM recurring_bills;
                DELETE FROM accounts;
                DELETE FROM categories;
                {seq_sql}
                COMMIT;
                """
            )

    def _apply_seed(self, conn: sqlite3.Connection) -> None:
        """Insert initial default accounts and categories."""
        if not schema.SEED_SQL.strip():
            return
        conn.executescript(
            f"""
            BEGIN IMMEDIATE;
            {schema.SEED_SQL}
            COMMIT;
            """
        )

    def _backup_database(self, source_conn: sqlite3.Connection, current_version: int) -> Path:
        """Create a WAL-safe backup copy before running schema migrations."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = self._db_path.with_name(
            f"{self._db_path.stem}.v{current_version}_{timestamp}.bak"
        )
        with closing(sqlite3.connect(backup_path)) as backup_conn:
            source_conn.backup(backup_conn)
        return backup_path

    def _apply_migration(self, conn: sqlite3.Connection, target_version: int) -> None:
        """Apply a single versioned SQL or callable migration step."""
        step = schema.MIGRATIONS[target_version]
        try:
            if isinstance(step, str):
                conn.executescript(
                    f"""
                    BEGIN IMMEDIATE;
                    {step}
                    PRAGMA user_version = {int(target_version)};
                    COMMIT;
                    """
                )
            elif callable(step):
                conn.execute("BEGIN IMMEDIATE;")
                step(conn)
                conn.execute(f"PRAGMA user_version = {int(target_version)};")
                conn.execute("COMMIT;")
            else:
                raise TypeError(f"Unsupported migration type for v{target_version}: {type(step)}")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise
