"""SQLite repository layer with automatic migrations, backups, and CRUD queries."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Final

from ngkos_cli import config
from ngkos_cli.config import AccountType, CategoryType
from ngkos_cli.domain.models import (
    Account,
    AccountBalance,
    BudgetStatus,
    Category,
    NewPlan,
    NewTransaction,
    Plan,
    PlanFilter,
    PlanGroup,
    PlanGroupSummary,
    PlanLink,
    RecurringBill,
    Transaction,
    TransactionFilter,
)
from ngkos_cli.exceptions import (
    AccountNotFoundError,
    BillNotFoundError,
    BudgetNotFoundError,
    CategoryNotFoundError,
    DatabaseError,
    DatabaseVersionError,
    DuplicateRecordError,
    PlanGroupNotFoundError,
    PlanLinkNotFoundError,
    PlanNotFoundError,
    TransactionNotFoundError,
)
from ngkos_cli.storage import schema
from ngkos_cli.utils.dates import format_month_key, shift_month, start_of_month

_TRANSACTION_SELECT: Final = """
SELECT
    t.id,
    t.type,
    t.amount,
    t.account_id,
    a.name AS account_name,
    t.to_account_id,
    ta.name AS to_account_name,
    t.category_id,
    c.name AS category_name,
    t.recurring_bill_id,
    rb.name AS recurring_bill_name,
    t.note,
    t.transaction_date,
    t.created_at,
    t.updated_at
FROM transactions t
JOIN accounts a ON a.id = t.account_id
LEFT JOIN accounts ta ON ta.id = t.to_account_id
LEFT JOIN categories c ON c.id = t.category_id
LEFT JOIN recurring_bills rb ON rb.id = t.recurring_bill_id
"""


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


class SqliteRepository:
    """SQLite persistence layer managing migrations and entity operations."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self._db_path = resolve_db_path(db_path)
        self._is_memory = str(self._db_path) == ":memory:"
        self._memory_conn: sqlite3.Connection | None = None
        if self._is_memory:
            self._memory_conn = sqlite3.connect(":memory:")
            self._memory_conn.row_factory = sqlite3.Row
        self.initialize()

    @property
    def db_path(self) -> Path:
        """Return the resolved path for the database."""
        return self._db_path

    def close(self) -> None:
        """Close persistent in-memory database connection if present."""
        if self._memory_conn is not None:
            self._memory_conn.close()
            self._memory_conn = None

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
                DELETE FROM transactions;
                DELETE FROM budgets;
                DELETE FROM recurring_bills;
                DELETE FROM accounts;
                DELETE FROM categories;
                {seq_sql}
                COMMIT;
                """
            )

    @contextmanager
    def connection(self, foreign_keys: bool = True) -> Iterator[sqlite3.Connection]:
        """Provide a transactional SQLite connection."""
        if self._is_memory:
            if self._memory_conn is None:
                self._memory_conn = sqlite3.connect(":memory:")
                self._memory_conn.row_factory = sqlite3.Row
            conn = self._memory_conn
        else:
            conn = sqlite3.connect(self._db_path)
            conn.row_factory = sqlite3.Row

        conn.execute(f"PRAGMA foreign_keys = {'ON' if foreign_keys else 'OFF'};")
        if not self._is_memory:
            conn.execute("PRAGMA journal_mode = WAL;")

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
                target_versions = range(
                    current_version + 1, config.DB_SCHEMA_VERSION + 1
                )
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

    def _backup_database(
        self, source_conn: sqlite3.Connection, current_version: int
    ) -> Path:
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
                raise TypeError(
                    f"Unsupported migration type for v{target_version}: {type(step)}"
                )
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK;")
            raise

    # ------------------------------------------------------------------
    # Accounts
    # ------------------------------------------------------------------

    def list_accounts(self, active_only: bool = True) -> list[Account]:
        """List financial accounts ordered by active status and name."""
        where = "WHERE is_active = 1" if active_only else ""
        with self.connection() as conn:
            rows = conn.execute(
                f"SELECT id, name, type, initial_balance, is_active, created_at "
                f"FROM accounts {where} ORDER BY is_active DESC, id ASC"
            ).fetchall()
        return [_row_to_account(row) for row in rows]

    def list_account_balances(self, active_only: bool = True) -> list[AccountBalance]:
        """Return accounts along with their computed current balances."""
        with self.connection() as conn:
            if active_only:
                rows = conn.execute(
                    "SELECT id, name, type, initial_balance, current_balance, 1 AS is_active "
                    "FROM v_account_balances ORDER BY id ASC"
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT
                        a.id,
                        a.name,
                        a.type,
                        a.initial_balance,
                        a.is_active,
                        a.initial_balance + COALESCE(SUM(
                            CASE
                                WHEN t.type = 'income' AND t.account_id = a.id THEN t.amount
                                WHEN t.type = 'expense' AND t.account_id = a.id THEN -t.amount
                                WHEN t.type = 'transfer' AND t.account_id = a.id THEN -t.amount
                                WHEN t.type = 'transfer' AND t.to_account_id = a.id THEN t.amount
                                ELSE 0
                            END
                        ), 0) AS current_balance
                    FROM accounts a
                    LEFT JOIN transactions t
                        ON a.id = t.account_id OR a.id = t.to_account_id
                    GROUP BY a.id, a.name, a.type, a.initial_balance, a.is_active
                    ORDER BY a.is_active DESC, a.id ASC
                    """
                ).fetchall()
        return [
            AccountBalance(
                id=int(row["id"]),
                name=str(row["name"]),
                type=row["type"],
                initial_balance=int(row["initial_balance"]),
                current_balance=int(row["current_balance"]),
                is_active=bool(row["is_active"]),
            )
            for row in rows
        ]

    def get_account(self, account_id: int) -> Account:
        """Fetch an account by ID."""
        with self.connection() as conn:
            row = conn.execute(
                "SELECT id, name, type, initial_balance, is_active, created_at "
                "FROM accounts WHERE id = ?",
                (account_id,),
            ).fetchone()
        if row is None:
            raise AccountNotFoundError(f"Account #{account_id} not found.")
        return _row_to_account(row)

    def create_account(
        self,
        name: str,
        account_type: AccountType,
        initial_balance: int = 0,
    ) -> Account:
        """Create a new financial account."""
        try:
            with self.connection() as conn:
                cursor = conn.execute(
                    "INSERT INTO accounts (name, type, initial_balance) VALUES (?, ?, ?)",
                    (name.strip(), account_type, initial_balance),
                )
                account_id = cursor.lastrowid
        except sqlite3.IntegrityError as err:
            raise DuplicateRecordError(f"Akun '{name}' sudah ada.") from err
        if account_id is None:
            raise DatabaseError("Failed to create account.")
        return self.get_account(int(account_id))

    def toggle_account(self, account_id: int) -> Account:
        """Toggle the `is_active` flag of an account."""
        with self.connection() as conn:
            cursor = conn.execute(
                "UPDATE accounts SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END "
                "WHERE id = ?",
                (account_id,),
            )
        if cursor.rowcount == 0:
            raise AccountNotFoundError(f"Account #{account_id} not found.")
        return self.get_account(account_id)

    # ------------------------------------------------------------------
    # Categories
    # ------------------------------------------------------------------

    def list_categories(
        self,
        category_type: CategoryType | None = None,
        active_only: bool = True,
    ) -> list[Category]:
        """List categories optionally filtered by type and active status."""
        clauses: list[str] = []
        params: list[object] = []
        if category_type is not None:
            clauses.append("type = ?")
            params.append(category_type)
        if active_only:
            clauses.append("is_active = 1")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.connection() as conn:
            rows = conn.execute(
                f"SELECT id, name, type, is_active FROM categories {where} "
                "ORDER BY type ASC, is_active DESC, id ASC",
                params,
            ).fetchall()
        return [_row_to_category(row) for row in rows]

    def get_category(self, category_id: int) -> Category:
        """Fetch a category by ID."""
        with self.connection() as conn:
            row = conn.execute(
                "SELECT id, name, type, is_active FROM categories WHERE id = ?",
                (category_id,),
            ).fetchone()
        if row is None:
            raise CategoryNotFoundError(f"Category #{category_id} not found.")
        return _row_to_category(row)

    def create_category(self, name: str, category_type: CategoryType) -> Category:
        """Create a new category."""
        try:
            with self.connection() as conn:
                cursor = conn.execute(
                    "INSERT INTO categories (name, type) VALUES (?, ?)",
                    (name.strip(), category_type),
                )
                category_id = cursor.lastrowid
        except sqlite3.IntegrityError as err:
            raise DuplicateRecordError(
                f"Kategori '{name}' untuk '{category_type}' sudah ada."
            ) from err
        if category_id is None:
            raise DatabaseError("Failed to create category.")
        return self.get_category(int(category_id))

    def toggle_category(self, category_id: int) -> Category:
        """Toggle the `is_active` flag of a category."""
        with self.connection() as conn:
            cursor = conn.execute(
                "UPDATE categories SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END "
                "WHERE id = ?",
                (category_id,),
            )
        if cursor.rowcount == 0:
            raise CategoryNotFoundError(f"Category #{category_id} not found.")
        return self.get_category(category_id)

    # ------------------------------------------------------------------
    # Transactions
    # ------------------------------------------------------------------

    def create_transaction(self, data: NewTransaction) -> Transaction:
        """Insert a new transaction record."""
        try:
            with self.connection() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO transactions (
                        type, amount, account_id, to_account_id,
                        category_id, recurring_bill_id, note, transaction_date
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        data.type,
                        data.amount,
                        data.account_id,
                        data.to_account_id,
                        data.category_id,
                        data.recurring_bill_id,
                        data.note.strip(),
                        data.transaction_date.isoformat(),
                    ),
                )
                tx_id = cursor.lastrowid
        except sqlite3.IntegrityError as err:
            raise DatabaseError(f"Failed to save transaction: {err}") from err
        if tx_id is None:
            raise DatabaseError("Failed to save transaction.")
        return self.get_transaction(int(tx_id))

    def update_transaction(
        self, transaction_id: int, data: NewTransaction
    ) -> Transaction:
        """Update an existing transaction record."""
        try:
            with self.connection() as conn:
                cursor = conn.execute(
                    """
                    UPDATE transactions
                    SET type = ?, amount = ?, account_id = ?, to_account_id = ?,
                        category_id = ?, recurring_bill_id = ?, note = ?, transaction_date = ?
                    WHERE id = ?
                    """,
                    (
                        data.type,
                        data.amount,
                        data.account_id,
                        data.to_account_id,
                        data.category_id,
                        data.recurring_bill_id,
                        data.note.strip(),
                        data.transaction_date.isoformat(),
                        transaction_id,
                    ),
                )
        except sqlite3.IntegrityError as err:
            raise DatabaseError(f"Failed to update transaction: {err}") from err
        if cursor.rowcount == 0:
            raise TransactionNotFoundError(transaction_id)
        return self.get_transaction(transaction_id)

    def delete_transaction(self, transaction_id: int) -> Transaction:
        """Delete a transaction and return the deleted record."""
        existing = self.get_transaction(transaction_id)
        with self.connection() as conn:
            cursor = conn.execute(
                "DELETE FROM transactions WHERE id = ?", (transaction_id,)
            )
        if cursor.rowcount == 0:
            raise TransactionNotFoundError(transaction_id)
        return existing

    def get_transaction(self, transaction_id: int) -> Transaction:
        """Fetch a single transaction with joined metadata."""
        with self.connection() as conn:
            row = conn.execute(
                f"{_TRANSACTION_SELECT} WHERE t.id = ?",
                (transaction_id,),
            ).fetchone()
        if row is None:
            raise TransactionNotFoundError(transaction_id)
        return _row_to_transaction(row)

    def list_transactions(
        self, filters: TransactionFilter | None = None
    ) -> list[Transaction]:
        """Query transactions with optional filters, ordered newest first."""
        f = filters or TransactionFilter()
        clauses: list[str] = []
        params: list[object] = []

        if f.date_from is not None:
            clauses.append("t.transaction_date >= ?")
            params.append(f.date_from.isoformat())
        if f.date_to is not None:
            clauses.append("t.transaction_date <= ?")
            params.append(f.date_to.isoformat())
        if f.search:
            like = f"%{f.search.strip()}%"
            clauses.append(
                "(t.note LIKE ? OR COALESCE(c.name, '') LIKE ? OR a.name LIKE ?)"
            )
            params.extend((like, like, like))
        if f.category_ids:
            placeholders = ", ".join("?" for _ in f.category_ids)
            clauses.append(f"t.category_id IN ({placeholders})")
            params.extend(f.category_ids)
        if f.account_id is not None:
            clauses.append("(t.account_id = ? OR t.to_account_id = ?)")
            params.extend((f.account_id, f.account_id))
        if f.transaction_type is not None:
            clauses.append("t.type = ?")
            params.append(f.transaction_type)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        limit_sql = ""
        if f.limit is not None:
            limit_sql = "LIMIT ?"
            params.append(f.limit)

        with self.connection() as conn:
            rows = conn.execute(
                f"{_TRANSACTION_SELECT} {where} "
                f"ORDER BY t.transaction_date DESC, t.id DESC {limit_sql}",
                params,
            ).fetchall()
        return [_row_to_transaction(row) for row in rows]

    def list_transactions_by_month(self, month: date) -> list[Transaction]:
        """List all transactions within the given calendar month, newest first."""
        first_day = start_of_month(month)
        next_month = shift_month(first_day, 1)
        with self.connection() as conn:
            rows = conn.execute(
                f"{_TRANSACTION_SELECT} "
                "WHERE t.transaction_date >= ? AND t.transaction_date < ? "
                "ORDER BY t.transaction_date DESC, t.id DESC",
                (first_day.isoformat(), next_month.isoformat()),
            ).fetchall()
        return [_row_to_transaction(row) for row in rows]

    def balance_before(self, target_date: date) -> int:
        """Compute cumulative balance across all accounts before `target_date`."""
        with self.connection() as conn:
            initial_row = conn.execute(
                "SELECT COALESCE(SUM(initial_balance), 0) FROM accounts"
            ).fetchone()
            tx_row = conn.execute(
                """
                SELECT COALESCE(SUM(
                    CASE
                        WHEN type = 'income' THEN amount
                        WHEN type = 'expense' THEN -amount
                        ELSE 0
                    END
                ), 0)
                FROM transactions
                WHERE transaction_date < ?
                """,
                (target_date.isoformat(),),
            ).fetchone()
        return int(initial_row[0]) + int(tx_row[0])

    # ------------------------------------------------------------------
    # Budgets
    # ------------------------------------------------------------------

    def upsert_budget(
        self, category_id: int, month: str, limit_amount: int
    ) -> BudgetStatus:
        """Create or update a monthly budget limit for a category."""
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO budgets (category_id, month, limit_amount)
                VALUES (?, ?, ?)
                ON CONFLICT(category_id, month) DO UPDATE
                SET limit_amount = excluded.limit_amount
                """,
                (category_id, month, limit_amount),
            )
        status = self.get_budget_status(category_id, month)
        if status is None:
            raise DatabaseError("Failed to read saved budget.")
        return status

    def delete_budget(self, category_id: int, month: str) -> None:
        """Delete a monthly budget entry."""
        with self.connection() as conn:
            cursor = conn.execute(
                "DELETE FROM budgets WHERE category_id = ? AND month = ?",
                (category_id, month),
            )
        if cursor.rowcount == 0:
            raise BudgetNotFoundError(
                f"Anggaran kategori #{category_id} untuk bulan {month} tidak ditemukan."
            )

    def list_budget_status(self, month: str) -> list[BudgetStatus]:
        """List all budget statuses for `month` (`YYYY-MM`)."""
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT budget_id, month, category_id, category_name,
                       limit_amount, spent_amount, remaining_amount, usage_percent
                FROM v_budget_status
                WHERE month = ?
                ORDER BY usage_percent DESC, category_name ASC
                """,
                (month,),
            ).fetchall()
        return [_row_to_budget_status(row) for row in rows]

    def get_budget_status(self, category_id: int, month: str) -> BudgetStatus | None:
        """Return budget status for a single category and month, if configured."""
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT budget_id, month, category_id, category_name,
                       limit_amount, spent_amount, remaining_amount, usage_percent
                FROM v_budget_status
                WHERE category_id = ? AND month = ?
                """,
                (category_id, month),
            ).fetchone()
        return None if row is None else _row_to_budget_status(row)

    # ------------------------------------------------------------------
    # Recurring Bills
    # ------------------------------------------------------------------

    def create_recurring_bill(
        self,
        name: str,
        amount: int,
        category_id: int,
        due_day: int,
        default_account_id: int | None = None,
    ) -> RecurringBill:
        """Create a new recurring monthly bill template."""
        try:
            with self.connection() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO recurring_bills (
                        name, amount, category_id, default_account_id, due_day
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (name.strip(), amount, category_id, default_account_id, due_day),
                )
                bill_id = cursor.lastrowid
        except sqlite3.IntegrityError as err:
            raise DuplicateRecordError(f"Tagihan '{name}' sudah ada.") from err
        if bill_id is None:
            raise DatabaseError("Failed to create recurring bill.")
        return self.get_recurring_bill(int(bill_id))

    def list_recurring_bills(self, active_only: bool = True) -> list[RecurringBill]:
        """List recurring bills ordered by due day and name."""
        where = "WHERE rb.is_active = 1" if active_only else ""
        with self.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT
                    rb.id, rb.name, rb.amount, rb.category_id,
                    c.name AS category_name,
                    rb.default_account_id,
                    a.name AS default_account_name,
                    rb.due_day, rb.is_active
                FROM recurring_bills rb
                JOIN categories c ON c.id = rb.category_id
                LEFT JOIN accounts a ON a.id = rb.default_account_id
                {where}
                ORDER BY rb.is_active DESC, rb.due_day ASC, rb.name ASC
                """
            ).fetchall()
        return [_row_to_recurring_bill(row) for row in rows]

    def get_recurring_bill(self, bill_id: int) -> RecurringBill:
        """Fetch a recurring bill by ID."""
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT
                    rb.id, rb.name, rb.amount, rb.category_id,
                    c.name AS category_name,
                    rb.default_account_id,
                    a.name AS default_account_name,
                    rb.due_day, rb.is_active
                FROM recurring_bills rb
                JOIN categories c ON c.id = rb.category_id
                LEFT JOIN accounts a ON a.id = rb.default_account_id
                WHERE rb.id = ?
                """,
                (bill_id,),
            ).fetchone()
        if row is None:
            raise BillNotFoundError(f"Recurring bill #{bill_id} not found.")
        return _row_to_recurring_bill(row)

    def toggle_recurring_bill(self, bill_id: int) -> RecurringBill:
        """Toggle the `is_active` flag of a recurring bill."""
        with self.connection() as conn:
            cursor = conn.execute(
                "UPDATE recurring_bills "
                "SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END "
                "WHERE id = ?",
                (bill_id,),
            )
        if cursor.rowcount == 0:
            raise BillNotFoundError(f"Recurring bill #{bill_id} not found.")
        return self.get_recurring_bill(bill_id)

    def list_bill_payments_for_month(
        self, month: date | str
    ) -> dict[int, tuple[int, int, date]]:
        """Map `recurring_bill_id` to `(transaction_id, total_paid, latest_date)` in a month."""
        month_key = month if isinstance(month, str) else format_month_key(month)
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    recurring_bill_id,
                    MAX(id) AS latest_tx_id,
                    SUM(amount) AS total_paid,
                    MAX(transaction_date) AS latest_date
                FROM transactions
                WHERE recurring_bill_id IS NOT NULL
                  AND strftime('%Y-%m', transaction_date) = ?
                GROUP BY recurring_bill_id
                """,
                (month_key,),
            ).fetchall()
        return {
            int(row["recurring_bill_id"]): (
                int(row["latest_tx_id"]),
                int(row["total_paid"]),
                date.fromisoformat(row["latest_date"]),
            )
            for row in rows
        }

    # ------------------------------------------------------------------
    # Plan Groups, Plans & Purchase Links
    # ------------------------------------------------------------------

    def list_plan_groups(self, include_archived: bool = False) -> list[PlanGroup]:
        """List purchase plan groups ordered by archive state, sort order, and name."""
        where = "" if include_archived else "WHERE is_archived = 0"
        with self.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT id, name, description, target_month, is_archived,
                       sort_order, created_at, updated_at
                FROM plan_groups
                {where}
                ORDER BY is_archived ASC, sort_order ASC, name ASC
                """
            ).fetchall()
        return [_row_to_plan_group(row) for row in rows]

    def list_plan_group_summaries(
        self, include_archived: bool = False
    ) -> list[PlanGroupSummary]:
        """List plan groups with aggregated item counts and budget totals."""
        where = "" if include_archived else "WHERE is_archived = 0"
        with self.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT
                    group_id, group_name, description, target_month,
                    is_archived, sort_order, total_items,
                    planned_count, bought_count, skipped_count,
                    planned_min_total, planned_max_total, actual_spent_total
                FROM v_plan_groups_summary
                {where}
                """
            ).fetchall()
        return [_row_to_plan_group_summary(row) for row in rows]

    def get_plan_group(self, group_id: int) -> PlanGroup:
        """Fetch a plan group by ID."""
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT id, name, description, target_month, is_archived,
                       sort_order, created_at, updated_at
                FROM plan_groups
                WHERE id = ?
                """,
                (group_id,),
            ).fetchone()
        if row is None:
            raise PlanGroupNotFoundError(f"Plan group #{group_id} not found.")
        return _row_to_plan_group(row)

    def create_plan_group(
        self,
        name: str,
        *,
        description: str = "",
        target_month: str | None = None,
        sort_order: int = 0,
    ) -> PlanGroup:
        """Create a new plan group."""
        try:
            with self.connection() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO plan_groups (name, description, target_month, sort_order)
                    VALUES (?, ?, ?, ?)
                    """,
                    (name.strip(), description.strip(), target_month, sort_order),
                )
                group_id = cursor.lastrowid
        except sqlite3.IntegrityError as err:
            raise DuplicateRecordError(f"Grup plan '{name}' sudah ada.") from err
        if group_id is None:
            raise DatabaseError("Failed to create plan group.")
        return self.get_plan_group(int(group_id))

    def update_plan_group(
        self,
        group_id: int,
        *,
        name: str,
        description: str,
        target_month: str | None,
        sort_order: int,
    ) -> PlanGroup:
        """Update metadata for an existing plan group."""
        try:
            with self.connection() as conn:
                cursor = conn.execute(
                    """
                    UPDATE plan_groups
                    SET name = ?, description = ?, target_month = ?, sort_order = ?
                    WHERE id = ?
                    """,
                    (
                        name.strip(),
                        description.strip(),
                        target_month,
                        sort_order,
                        group_id,
                    ),
                )
        except sqlite3.IntegrityError as err:
            raise DuplicateRecordError(f"Grup plan '{name}' sudah ada.") from err
        if cursor.rowcount == 0:
            raise PlanGroupNotFoundError(f"Plan group #{group_id} not found.")
        return self.get_plan_group(group_id)

    def toggle_plan_group_archive(self, group_id: int) -> PlanGroup:
        """Toggle `is_archived` flag on a plan group."""
        with self.connection() as conn:
            cursor = conn.execute(
                "UPDATE plan_groups "
                "SET is_archived = CASE WHEN is_archived = 1 THEN 0 ELSE 1 END "
                "WHERE id = ?",
                (group_id,),
            )
        if cursor.rowcount == 0:
            raise PlanGroupNotFoundError(f"Plan group #{group_id} not found.")
        return self.get_plan_group(group_id)

    def delete_plan_group(self, group_id: int) -> PlanGroup:
        """Delete a plan group (plans inside remain ungrouped with NULL `group_id`)."""
        existing = self.get_plan_group(group_id)
        with self.connection() as conn:
            cursor = conn.execute(
                "DELETE FROM plan_groups WHERE id = ?", (group_id,)
            )
        if cursor.rowcount == 0:
            raise PlanGroupNotFoundError(f"Plan group #{group_id} not found.")
        return existing

    def list_plans(self, filters: PlanFilter | None = None) -> list[Plan]:
        """List purchase plans filtered by group, status, priority, or search text."""
        f = filters or PlanFilter()
        clauses: list[str] = []
        params: list[object] = []

        if not f.include_archived_groups and f.group_id is None:
            clauses.append("(v.group_id IS NULL OR COALESCE(pg.is_archived, 0) = 0)")
        if f.group_id is not None:
            clauses.append("v.group_id = ?")
            params.append(f.group_id)
        if f.status is not None:
            clauses.append("v.status = ?")
            params.append(f.status)
        if f.priority is not None:
            clauses.append("v.priority = ?")
            params.append(f.priority)
        if f.search:
            like = f"%{f.search.strip()}%"
            clauses.append(
                "(v.name LIKE ? OR v.note LIKE ? OR COALESCE(v.group_name, '') LIKE ?)"
            )
            params.extend((like, like, like))

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT v.*
                FROM v_plans_detail v
                LEFT JOIN plan_groups pg ON pg.id = v.group_id
                {where}
                ORDER BY
                    CASE v.status
                        WHEN 'planned' THEN 0
                        WHEN 'bought' THEN 1
                        ELSE 2
                    END ASC,
                    CASE v.priority
                        WHEN 'high' THEN 0
                        WHEN 'medium' THEN 1
                        ELSE 2
                    END ASC,
                    v.id DESC
                """,
                params,
            ).fetchall()
        return [_row_to_plan(row) for row in rows]

    def get_plan(self, plan_id: int) -> Plan:
        """Fetch a single purchase plan detail row by ID."""
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM v_plans_detail WHERE id = ?",
                (plan_id,),
            ).fetchone()
        if row is None:
            raise PlanNotFoundError(f"Plan #{plan_id} not found.")
        return _row_to_plan(row)

    def create_plan(self, data: NewPlan) -> Plan:
        """Create a new purchase plan."""
        try:
            with self.connection() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO plans (
                        group_id, name, quantity, min_budget, max_budget,
                        actual_price, status, priority, category_id, account_id,
                        transaction_id, target_date, purchased_at, note
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        data.group_id,
                        data.name.strip(),
                        data.quantity,
                        data.min_budget,
                        data.max_budget,
                        data.actual_price,
                        data.status,
                        data.priority,
                        data.category_id,
                        data.account_id,
                        data.transaction_id,
                        None if data.target_date is None else data.target_date.isoformat(),
                        None if data.purchased_at is None else data.purchased_at.isoformat(),
                        data.note.strip(),
                    ),
                )
                plan_id = cursor.lastrowid
        except sqlite3.IntegrityError as err:
            raise DatabaseError(f"Failed to create plan: {err}") from err
        if plan_id is None:
            raise DatabaseError("Failed to create plan.")
        return self.get_plan(int(plan_id))

    def update_plan(self, plan_id: int, data: NewPlan) -> Plan:
        """Update an existing purchase plan."""
        try:
            with self.connection() as conn:
                cursor = conn.execute(
                    """
                    UPDATE plans
                    SET group_id = ?, name = ?, quantity = ?, min_budget = ?, max_budget = ?,
                        actual_price = ?, status = ?, priority = ?, category_id = ?,
                        account_id = ?, transaction_id = ?, target_date = ?,
                        purchased_at = ?, note = ?
                    WHERE id = ?
                    """,
                    (
                        data.group_id,
                        data.name.strip(),
                        data.quantity,
                        data.min_budget,
                        data.max_budget,
                        data.actual_price,
                        data.status,
                        data.priority,
                        data.category_id,
                        data.account_id,
                        data.transaction_id,
                        None if data.target_date is None else data.target_date.isoformat(),
                        None if data.purchased_at is None else data.purchased_at.isoformat(),
                        data.note.strip(),
                        plan_id,
                    ),
                )
        except sqlite3.IntegrityError as err:
            raise DatabaseError(f"Failed to update plan: {err}") from err
        if cursor.rowcount == 0:
            raise PlanNotFoundError(f"Plan #{plan_id} not found.")
        return self.get_plan(plan_id)

    def delete_plan(self, plan_id: int) -> Plan:
        """Delete a purchase plan and its cascade-linked URLs."""
        existing = self.get_plan(plan_id)
        with self.connection() as conn:
            cursor = conn.execute("DELETE FROM plans WHERE id = ?", (plan_id,))
        if cursor.rowcount == 0:
            raise PlanNotFoundError(f"Plan #{plan_id} not found.")
        return existing

    def list_plan_links(self, plan_id: int) -> list[PlanLink]:
        """List purchase links attached to a plan, primary first."""
        with self.connection() as conn:
            rows = conn.execute(
                """
                SELECT id, plan_id, title, url, listed_price, is_primary, created_at
                FROM plan_links
                WHERE plan_id = ?
                ORDER BY is_primary DESC, id ASC
                """,
                (plan_id,),
            ).fetchall()
        return [_row_to_plan_link(row) for row in rows]

    def get_plan_link(self, link_id: int) -> PlanLink:
        """Fetch a single purchase link by ID."""
        with self.connection() as conn:
            row = conn.execute(
                """
                SELECT id, plan_id, title, url, listed_price, is_primary, created_at
                FROM plan_links
                WHERE id = ?
                """,
                (link_id,),
            ).fetchone()
        if row is None:
            raise PlanLinkNotFoundError(f"Plan link #{link_id} not found.")
        return _row_to_plan_link(row)

    def add_plan_link(
        self,
        plan_id: int,
        url: str,
        *,
        title: str = "",
        listed_price: int | None = None,
        is_primary: bool = False,
    ) -> PlanLink:
        """Add a purchase link to a plan, enforcing single primary link per plan."""
        try:
            with self.connection() as conn:
                if is_primary:
                    conn.execute(
                        "UPDATE plan_links SET is_primary = 0 WHERE plan_id = ?",
                        (plan_id,),
                    )
                cursor = conn.execute(
                    """
                    INSERT INTO plan_links (plan_id, title, url, listed_price, is_primary)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        plan_id,
                        title.strip(),
                        url.strip(),
                        listed_price,
                        1 if is_primary else 0,
                    ),
                )
                link_id = cursor.lastrowid
        except sqlite3.IntegrityError as err:
            raise DatabaseError(f"Failed to add plan link: {err}") from err
        if link_id is None:
            raise DatabaseError("Failed to add plan link.")
        return self.get_plan_link(int(link_id))

    def set_primary_plan_link(self, link_id: int) -> PlanLink:
        """Mark a purchase link as the primary link for its plan."""
        link = self.get_plan_link(link_id)
        with self.connection() as conn:
            conn.execute(
                "UPDATE plan_links SET is_primary = 0 WHERE plan_id = ?",
                (link.plan_id,),
            )
            conn.execute(
                "UPDATE plan_links SET is_primary = 1 WHERE id = ?",
                (link_id,),
            )
        return self.get_plan_link(link_id)

    def delete_plan_link(self, link_id: int) -> PlanLink:
        """Delete a purchase link by ID."""
        existing = self.get_plan_link(link_id)
        with self.connection() as conn:
            cursor = conn.execute(
                "DELETE FROM plan_links WHERE id = ?", (link_id,)
            )
        if cursor.rowcount == 0:
            raise PlanLinkNotFoundError(f"Plan link #{link_id} not found.")
        return existing


def _row_to_plan_group(row: sqlite3.Row) -> PlanGroup:
    return PlanGroup(
        id=int(row["id"]),
        name=str(row["name"]),
        description=str(row["description"]),
        target_month=None if row["target_month"] is None else str(row["target_month"]),
        is_archived=bool(row["is_archived"]),
        sort_order=int(row["sort_order"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def _row_to_plan_group_summary(row: sqlite3.Row) -> PlanGroupSummary:
    return PlanGroupSummary(
        group_id=int(row["group_id"]),
        group_name=str(row["group_name"]),
        description=str(row["description"]),
        target_month=None if row["target_month"] is None else str(row["target_month"]),
        is_archived=bool(row["is_archived"]),
        sort_order=int(row["sort_order"]),
        total_items=int(row["total_items"]),
        planned_count=int(row["planned_count"]),
        bought_count=int(row["bought_count"]),
        skipped_count=int(row["skipped_count"]),
        planned_min_total=int(row["planned_min_total"]),
        planned_max_total=int(row["planned_max_total"]),
        actual_spent_total=int(row["actual_spent_total"]),
    )


def _row_to_plan(row: sqlite3.Row) -> Plan:
    return Plan(
        id=int(row["id"]),
        group_id=None if row["group_id"] is None else int(row["group_id"]),
        group_name=None if row["group_name"] is None else str(row["group_name"]),
        name=str(row["name"]),
        quantity=int(row["quantity"]),
        min_budget=int(row["min_budget"]),
        max_budget=None if row["max_budget"] is None else int(row["max_budget"]),
        actual_price=None if row["actual_price"] is None else int(row["actual_price"]),
        status=row["status"],
        priority=row["priority"],
        category_id=None if row["category_id"] is None else int(row["category_id"]),
        category_name=(
            None if row["category_name"] is None else str(row["category_name"])
        ),
        account_id=None if row["account_id"] is None else int(row["account_id"]),
        account_name=None if row["account_name"] is None else str(row["account_name"]),
        transaction_id=(
            None if row["transaction_id"] is None else int(row["transaction_id"])
        ),
        target_date=(
            None
            if row["target_date"] is None
            else date.fromisoformat(str(row["target_date"]))
        ),
        purchased_at=(
            None
            if row["purchased_at"] is None
            else date.fromisoformat(str(row["purchased_at"]))
        ),
        note=str(row["note"]),
        link_count=int(row["link_count"]),
        primary_link=None if row["primary_link"] is None else str(row["primary_link"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def _row_to_plan_link(row: sqlite3.Row) -> PlanLink:
    return PlanLink(
        id=int(row["id"]),
        plan_id=int(row["plan_id"]),
        title=str(row["title"]),
        url=str(row["url"]),
        listed_price=None if row["listed_price"] is None else int(row["listed_price"]),
        is_primary=bool(row["is_primary"]),
        created_at=str(row["created_at"]),
    )


def _row_to_account(row: sqlite3.Row) -> Account:
    return Account(
        id=int(row["id"]),
        name=str(row["name"]),
        type=row["type"],
        initial_balance=int(row["initial_balance"]),
        is_active=bool(row["is_active"]),
        created_at=str(row["created_at"]),
    )


def _row_to_category(row: sqlite3.Row) -> Category:
    return Category(
        id=int(row["id"]),
        name=str(row["name"]),
        type=row["type"],
        is_active=bool(row["is_active"]),
    )


def _row_to_transaction(row: sqlite3.Row) -> Transaction:
    return Transaction(
        id=int(row["id"]),
        type=row["type"],
        amount=int(row["amount"]),
        account_id=int(row["account_id"]),
        account_name=str(row["account_name"]),
        to_account_id=(
            None if row["to_account_id"] is None else int(row["to_account_id"])
        ),
        to_account_name=(
            None if row["to_account_name"] is None else str(row["to_account_name"])
        ),
        category_id=None if row["category_id"] is None else int(row["category_id"]),
        category_name=(
            None if row["category_name"] is None else str(row["category_name"])
        ),
        recurring_bill_id=(
            None
            if row["recurring_bill_id"] is None
            else int(row["recurring_bill_id"])
        ),
        recurring_bill_name=(
            None
            if row["recurring_bill_name"] is None
            else str(row["recurring_bill_name"])
        ),
        note=str(row["note"]),
        transaction_date=date.fromisoformat(row["transaction_date"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def _row_to_budget_status(row: sqlite3.Row) -> BudgetStatus:
    return BudgetStatus(
        budget_id=int(row["budget_id"]),
        month=str(row["month"]),
        category_id=int(row["category_id"]),
        category_name=str(row["category_name"]),
        limit_amount=int(row["limit_amount"]),
        spent_amount=int(row["spent_amount"]),
        remaining_amount=int(row["remaining_amount"]),
        usage_percent=float(row["usage_percent"]),
    )


def _row_to_recurring_bill(row: sqlite3.Row) -> RecurringBill:
    return RecurringBill(
        id=int(row["id"]),
        name=str(row["name"]),
        amount=int(row["amount"]),
        category_id=int(row["category_id"]),
        category_name=str(row["category_name"]),
        default_account_id=(
            None
            if row["default_account_id"] is None
            else int(row["default_account_id"])
        ),
        default_account_name=(
            None
            if row["default_account_name"] is None
            else str(row["default_account_name"])
        ),
        due_day=int(row["due_day"]),
        is_active=bool(row["is_active"]),
    )
