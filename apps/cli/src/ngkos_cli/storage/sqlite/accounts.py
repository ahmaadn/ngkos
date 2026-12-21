"""SQLite persistence operations for accounts and categories."""

from __future__ import annotations

import sqlite3

from ngkos_cli.config import AccountType, CategoryType
from ngkos_cli.domain.models import Account, AccountBalance, Category
from ngkos_cli.exceptions import (
    AccountNotFoundError,
    CategoryNotFoundError,
    DatabaseError,
    DuplicateRecordError,
)
from ngkos_cli.storage.sqlite.connection import SqliteConnectionManager
from ngkos_cli.storage.sqlite.mappers import (
    row_to_account,
    row_to_account_balance,
    row_to_category,
)

__all__ = ("SqliteAccountStore",)


class SqliteAccountStore:
    """SQLite store for financial accounts and categories."""

    def __init__(self, db: SqliteConnectionManager) -> None:
        self._db = db

    # ------------------------------------------------------------------
    # Accounts
    # ------------------------------------------------------------------

    def list_accounts(self, active_only: bool = True) -> list[Account]:
        """List financial accounts ordered by active status and ID."""
        where = "WHERE is_active = 1" if active_only else ""
        with self._db.connection() as conn:
            rows = conn.execute(
                f"SELECT id, name, type, initial_balance, is_active, created_at "
                f"FROM accounts {where} ORDER BY is_active DESC, id ASC"
            ).fetchall()
        return [row_to_account(row) for row in rows]

    def list_account_balances(self, active_only: bool = True) -> list[AccountBalance]:
        """Return accounts along with their computed current balances."""
        with self._db.connection() as conn:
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
                        ON t.parent_transaction_id IS NULL
                        AND (a.id = t.account_id OR a.id = t.to_account_id)
                    GROUP BY a.id, a.name, a.type, a.initial_balance, a.is_active
                    ORDER BY a.is_active DESC, a.id ASC
                    """
                ).fetchall()
        return [row_to_account_balance(row) for row in rows]

    def get_account(self, account_id: int) -> Account:
        """Fetch an account by ID."""
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT id, name, type, initial_balance, is_active, created_at "
                "FROM accounts WHERE id = ?",
                (account_id,),
            ).fetchone()
        if row is None:
            raise AccountNotFoundError(f"Account #{account_id} not found.")
        return row_to_account(row)

    def create_account(
        self,
        name: str,
        account_type: AccountType,
        initial_balance: int = 0,
    ) -> Account:
        """Create a new financial account."""
        try:
            with self._db.connection() as conn:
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
        with self._db.connection() as conn:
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
        with self._db.connection() as conn:
            rows = conn.execute(
                f"SELECT id, name, type, is_active FROM categories {where} "
                "ORDER BY type ASC, is_active DESC, id ASC",
                params,
            ).fetchall()
        return [row_to_category(row) for row in rows]

    def get_category(self, category_id: int) -> Category:
        """Fetch a category by ID."""
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT id, name, type, is_active FROM categories WHERE id = ?",
                (category_id,),
            ).fetchone()
        if row is None:
            raise CategoryNotFoundError(f"Category #{category_id} not found.")
        return row_to_category(row)

    def create_category(self, name: str, category_type: CategoryType) -> Category:
        """Create a new category."""
        try:
            with self._db.connection() as conn:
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
        with self._db.connection() as conn:
            cursor = conn.execute(
                "UPDATE categories SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END "
                "WHERE id = ?",
                (category_id,),
            )
        if cursor.rowcount == 0:
            raise CategoryNotFoundError(f"Category #{category_id} not found.")
        return self.get_category(category_id)
