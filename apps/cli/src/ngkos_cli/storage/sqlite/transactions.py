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
    t.parent_transaction_id,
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
    t.updated_at,
    COALESCE(cs.detail_count, 0) AS detail_count,
    COALESCE(cs.allocated_amount, 0) AS allocated_amount,
    0 AS is_remainder
FROM transactions t
JOIN accounts a ON a.id = t.account_id
LEFT JOIN accounts ta ON ta.id = t.to_account_id
LEFT JOIN categories c ON c.id = t.category_id
LEFT JOIN recurring_bills rb ON rb.id = t.recurring_bill_id
LEFT JOIN (
    SELECT
        parent_transaction_id,
        COUNT(*) AS detail_count,
        SUM(amount) AS allocated_amount
    FROM transactions
    WHERE parent_transaction_id IS NOT NULL
    GROUP BY parent_transaction_id
) cs ON cs.parent_transaction_id = t.id
"""

_EFFECTIVE_TRANSACTION_SELECT: Final = """
SELECT
    t.id,
    t.parent_transaction_id,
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
    t.updated_at,
    t.detail_count,
    t.allocated_amount,
    t.is_remainder
FROM v_effective_transactions t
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
                        category_id, recurring_bill_id, parent_transaction_id,
                        note, transaction_date
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        data.type,
                        data.amount,
                        data.account_id,
                        data.to_account_id,
                        data.category_id,
                        data.recurring_bill_id,
                        data.parent_transaction_id,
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

    def create_detail_and_raise_parent(
        self, data: NewTransaction, new_parent_amount: int
    ) -> Transaction:
        """Atomically raise parent expense amount and insert a new detail row."""
        if data.parent_transaction_id is None:
            raise DatabaseError("Detail transaction requires a parent_transaction_id.")
        parent_id = data.parent_transaction_id
        try:
            with self._db.connection() as conn:
                parent_cursor = conn.execute(
                    """
                    UPDATE transactions
                    SET amount = ?
                    WHERE id = ? AND parent_transaction_id IS NULL AND type = 'expense'
                    """,
                    (new_parent_amount, parent_id),
                )
                if parent_cursor.rowcount == 0:
                    raise TransactionNotFoundError(parent_id)
                cursor = conn.execute(
                    """
                    INSERT INTO transactions (
                        type, amount, account_id, to_account_id,
                        category_id, recurring_bill_id, parent_transaction_id,
                        note, transaction_date
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        data.type,
                        data.amount,
                        data.account_id,
                        data.to_account_id,
                        data.category_id,
                        data.recurring_bill_id,
                        parent_id,
                        data.note.strip(),
                        data.transaction_date.isoformat(),
                    ),
                )
                tx_id = cursor.lastrowid
        except sqlite3.IntegrityError as err:
            raise DatabaseError(f"Failed to save detail transaction: {err}") from err
        if tx_id is None:
            raise DatabaseError("Failed to save detail transaction.")
        return self.get_transaction(int(tx_id))

    def update_transaction(self, transaction_id: int, data: NewTransaction) -> Transaction:
        """Update an existing transaction record."""
        try:
            with self._db.connection() as conn:
                cursor = conn.execute(
                    """
                    UPDATE transactions
                    SET type = ?, amount = ?, account_id = ?, to_account_id = ?,
                        category_id = ?, recurring_bill_id = ?, parent_transaction_id = ?,
                        note = ?, transaction_date = ?
                    WHERE id = ?
                    """,
                    (
                        data.type,
                        data.amount,
                        data.account_id,
                        data.to_account_id,
                        data.category_id,
                        data.recurring_bill_id,
                        data.parent_transaction_id,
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

    def update_detail_and_raise_parent(
        self,
        transaction_id: int,
        data: NewTransaction,
        parent_id: int,
        new_parent_amount: int,
    ) -> Transaction:
        """Atomically raise parent expense amount and update a child detail row."""
        try:
            with self._db.connection() as conn:
                parent_cursor = conn.execute(
                    """
                    UPDATE transactions
                    SET amount = ?
                    WHERE id = ? AND parent_transaction_id IS NULL AND type = 'expense'
                    """,
                    (new_parent_amount, parent_id),
                )
                if parent_cursor.rowcount == 0:
                    raise TransactionNotFoundError(parent_id)
                cursor = conn.execute(
                    """
                    UPDATE transactions
                    SET type = ?, amount = ?, account_id = ?, to_account_id = ?,
                        category_id = ?, recurring_bill_id = ?, parent_transaction_id = ?,
                        note = ?, transaction_date = ?
                    WHERE id = ?
                    """,
                    (
                        data.type,
                        data.amount,
                        data.account_id,
                        data.to_account_id,
                        data.category_id,
                        data.recurring_bill_id,
                        data.parent_transaction_id,
                        data.note.strip(),
                        data.transaction_date.isoformat(),
                        transaction_id,
                    ),
                )
                if cursor.rowcount == 0:
                    raise TransactionNotFoundError(transaction_id)
        except sqlite3.IntegrityError as err:
            raise DatabaseError(f"Failed to update detail transaction: {err}") from err
        return self.get_transaction(transaction_id)

    def update_parent_with_sync(self, transaction_id: int, data: NewTransaction) -> Transaction:
        """Atomically update a parent transaction and sync account/date to all children."""
        try:
            with self._db.connection() as conn:
                cursor = conn.execute(
                    """
                    UPDATE transactions
                    SET type = ?, amount = ?, account_id = ?, to_account_id = ?,
                        category_id = ?, recurring_bill_id = ?, parent_transaction_id = ?,
                        note = ?, transaction_date = ?
                    WHERE id = ?
                    """,
                    (
                        data.type,
                        data.amount,
                        data.account_id,
                        data.to_account_id,
                        data.category_id,
                        data.recurring_bill_id,
                        data.parent_transaction_id,
                        data.note.strip(),
                        data.transaction_date.isoformat(),
                        transaction_id,
                    ),
                )
                if cursor.rowcount == 0:
                    raise TransactionNotFoundError(transaction_id)
                conn.execute(
                    """
                    UPDATE transactions
                    SET account_id = ?, transaction_date = ?
                    WHERE parent_transaction_id = ?
                    """,
                    (
                        data.account_id,
                        data.transaction_date.isoformat(),
                        transaction_id,
                    ),
                )
        except sqlite3.IntegrityError as err:
            raise DatabaseError(f"Failed to update parent transaction: {err}") from err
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
        where_params: list[object] = []
        select_params: list[object] = []

        is_parent_only_mode = f.parent_transaction_id is None and not f.include_children
        matched_child_col = "NULL AS matched_child_note"

        if f.parent_transaction_id is not None:
            clauses.append("t.parent_transaction_id = ?")
            where_params.append(f.parent_transaction_id)
            order_by = "ORDER BY t.id ASC"
        else:
            if not f.include_children:
                clauses.append("t.parent_transaction_id IS NULL")
            order_by = "ORDER BY t.transaction_date DESC, t.id DESC"

        if f.date_from is not None:
            clauses.append("t.transaction_date >= ?")
            where_params.append(f.date_from.isoformat())
        if f.date_to is not None:
            clauses.append("t.transaction_date <= ?")
            where_params.append(f.date_to.isoformat())
        search_term = f.search.strip() if f.search else ""
        if search_term:
            like = f"%{search_term}%"
            if is_parent_only_mode:
                matched_child_col = (
                    "CASE "
                    "WHEN t.note LIKE ? OR COALESCE(c.name, '') LIKE ? OR a.name LIKE ? "
                    "OR COALESCE(ta.name, '') LIKE ? "
                    "THEN NULL "
                    "ELSE ("
                    "SELECT ch.note FROM transactions ch "
                    "LEFT JOIN categories cc ON cc.id = ch.category_id "
                    "WHERE ch.parent_transaction_id = t.id "
                    "AND (ch.note LIKE ? OR COALESCE(cc.name, '') LIKE ?) "
                    "ORDER BY ch.id ASC LIMIT 1"
                    ") END AS matched_child_note"
                )
                select_params.extend((like, like, like, like, like, like))
                clauses.append(
                    "(t.note LIKE ? OR COALESCE(c.name, '') LIKE ? OR a.name LIKE ? "
                    "OR COALESCE(ta.name, '') LIKE ? "
                    "OR EXISTS ("
                    "SELECT 1 FROM transactions ch "
                    "LEFT JOIN categories cc ON cc.id = ch.category_id "
                    "WHERE ch.parent_transaction_id = t.id "
                    "AND (ch.note LIKE ? OR COALESCE(cc.name, '') LIKE ?)"
                    "))"
                )
                where_params.extend((like, like, like, like, like, like))
            else:
                clauses.append(
                    "(t.note LIKE ? OR COALESCE(c.name, '') LIKE ? "
                    "OR a.name LIKE ? OR COALESCE(ta.name, '') LIKE ?)"
                )
                where_params.extend((like, like, like, like))
        if f.category_ids:
            placeholders = ", ".join("?" for _ in f.category_ids)
            if is_parent_only_mode:
                clauses.append(
                    f"(t.category_id IN ({placeholders}) "
                    "OR EXISTS ("
                    "SELECT 1 FROM transactions ch "
                    "WHERE ch.parent_transaction_id = t.id "
                    f"AND ch.category_id IN ({placeholders})"
                    "))"
                )
                where_params.extend(f.category_ids)
                where_params.extend(f.category_ids)
            else:
                clauses.append(f"t.category_id IN ({placeholders})")
                where_params.extend(f.category_ids)
        if f.account_id is not None:
            clauses.append("(t.account_id = ? OR t.to_account_id = ?)")
            where_params.extend((f.account_id, f.account_id))
        if f.transaction_type is not None:
            clauses.append("t.type = ?")
            where_params.append(f.transaction_type)

        select_sql = f"""
        SELECT
            t.id,
            t.parent_transaction_id,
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
            t.updated_at,
            COALESCE(cs.detail_count, 0) AS detail_count,
            COALESCE(cs.allocated_amount, 0) AS allocated_amount,
            0 AS is_remainder,
            {matched_child_col}
        FROM transactions t
        JOIN accounts a ON a.id = t.account_id
        LEFT JOIN accounts ta ON ta.id = t.to_account_id
        LEFT JOIN categories c ON c.id = t.category_id
        LEFT JOIN recurring_bills rb ON rb.id = t.recurring_bill_id
        LEFT JOIN (
            SELECT
                parent_transaction_id,
                COUNT(*) AS detail_count,
                SUM(amount) AS allocated_amount
            FROM transactions
            WHERE parent_transaction_id IS NOT NULL
            GROUP BY parent_transaction_id
        ) cs ON cs.parent_transaction_id = t.id
        """

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        limit_sql = ""
        params = [*select_params, *where_params]
        if f.limit is not None:
            limit_sql = "LIMIT ?"
            params.append(f.limit)

        with self._db.connection() as conn:
            rows = conn.execute(
                f"{select_sql} {where} {order_by} {limit_sql}",
                params,
            ).fetchall()
        return [row_to_transaction(row) for row in rows]

    def list_transaction_children(self, parent_id: int) -> list[Transaction]:
        """List all child detail transactions belonging to `parent_id`, ordered oldest first."""
        return self.list_transactions(TransactionFilter(parent_transaction_id=parent_id))

    def list_transactions_by_month(self, month: date) -> list[Transaction]:
        """List all top-level transactions within the given calendar month, newest first."""
        first_day = start_of_month(month)
        next_month = shift_month(first_day, 1)
        with self._db.connection() as conn:
            rows = conn.execute(
                f"{_TRANSACTION_SELECT} "
                "WHERE t.parent_transaction_id IS NULL "
                "AND t.transaction_date >= ? AND t.transaction_date < ? "
                "ORDER BY t.transaction_date DESC, t.id DESC",
                (first_day.isoformat(), next_month.isoformat()),
            ).fetchall()
        return [row_to_transaction(row) for row in rows]

    def list_effective_transactions(
        self, filters: TransactionFilter | None = None
    ) -> list[Transaction]:
        """Query effective category-level rows (children + positive parent remainders)."""
        f = filters or TransactionFilter()
        clauses: list[str] = []
        params: list[object] = []

        if f.date_from is not None:
            clauses.append("t.transaction_date >= ?")
            params.append(f.date_from.isoformat())
        if f.date_to is not None:
            clauses.append("t.transaction_date <= ?")
            params.append(f.date_to.isoformat())
        search_term = f.search.strip() if f.search else ""
        if search_term:
            like = f"%{search_term}%"
            clauses.append(
                "(t.note LIKE ? OR COALESCE(c.name, '') LIKE ? "
                "OR a.name LIKE ? OR COALESCE(ta.name, '') LIKE ?)"
            )
            params.extend((like, like, like, like))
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
                f"{_EFFECTIVE_TRANSACTION_SELECT} {where} "
                f"ORDER BY t.transaction_date DESC, t.id DESC {limit_sql}",
                params,
            ).fetchall()
        return [row_to_transaction(row) for row in rows]

    def list_effective_transactions_by_month(self, month: date) -> list[Transaction]:
        """List all effective transactions within the given calendar month, newest first."""
        first_day = start_of_month(month)
        next_month = shift_month(first_day, 1)
        with self._db.connection() as conn:
            rows = conn.execute(
                f"{_EFFECTIVE_TRANSACTION_SELECT} "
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
                WHERE parent_transaction_id IS NULL
                  AND transaction_date < ?
                """,
                (target_date.isoformat(),),
            ).fetchone()
        return int(initial_row[0]) + int(tx_row[0])
