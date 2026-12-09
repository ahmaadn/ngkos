"""SQLite persistence operations for transactions and historical balances."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Final

from ngkos_cli.domain.models import NewTransaction, Transaction, TransactionFilter
from ngkos_cli.exceptions import DatabaseError, TransactionNotFoundError
from ngkos_cli.storage.sqlite.connection import SqliteConnectionManager
from ngkos_cli.storage.sqlite.mappers import row_to_transaction
from ngkos_cli.utils.dates import shift_month, start_of_month

__all__ = ("SqliteTransactionStore",)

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


class SqliteTransactionStore:
    """SQLite store for ledger transactions and cumulative balances."""

    def __init__(self, db: SqliteConnectionManager) -> None:
        self._db = db

    def create_transaction(self, data: NewTransaction) -> Transaction:
        """Insert a new transaction record."""
        try:
            with self._db.connection() as conn:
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

    def update_transaction(self, transaction_id: int, data: NewTransaction) -> Transaction:
        """Update an existing transaction record."""
        try:
            with self._db.connection() as conn:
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
        with self._db.connection() as conn:
            cursor = conn.execute("DELETE FROM transactions WHERE id = ?", (transaction_id,))
        if cursor.rowcount == 0:
            raise TransactionNotFoundError(transaction_id)
        return existing

    def get_transaction(self, transaction_id: int) -> Transaction:
        """Fetch a single transaction with joined metadata."""
        with self._db.connection() as conn:
            row = conn.execute(
                f"{_TRANSACTION_SELECT} WHERE t.id = ?",
                (transaction_id,),
            ).fetchone()
        if row is None:
            raise TransactionNotFoundError(transaction_id)
        return row_to_transaction(row)

    def list_transactions(self, filters: TransactionFilter | None = None) -> list[Transaction]:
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
            clauses.append("(t.note LIKE ? OR COALESCE(c.name, '') LIKE ? OR a.name LIKE ?)")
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

        with self._db.connection() as conn:
            rows = conn.execute(
                f"{_TRANSACTION_SELECT} {where} "
                f"ORDER BY t.transaction_date DESC, t.id DESC {limit_sql}",
                params,
            ).fetchall()
        return [row_to_transaction(row) for row in rows]

    def list_transactions_by_month(self, month: date) -> list[Transaction]:
        """List all transactions within the given calendar month, newest first."""
        first_day = start_of_month(month)
        next_month = shift_month(first_day, 1)
        with self._db.connection() as conn:
            rows = conn.execute(
                f"{_TRANSACTION_SELECT} "
                "WHERE t.transaction_date >= ? AND t.transaction_date < ? "
                "ORDER BY t.transaction_date DESC, t.id DESC",
                (first_day.isoformat(), next_month.isoformat()),
            ).fetchall()
        return [row_to_transaction(row) for row in rows]

    def balance_before(self, target_date: date) -> int:
        """Compute cumulative balance across all accounts before `target_date`."""
        with self._db.connection() as conn:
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
