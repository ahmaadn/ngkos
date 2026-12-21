"""SQLite persistence operations for budgets and recurring bills."""

from __future__ import annotations

import sqlite3
from datetime import date

from ngkos_cli.domain.models import BudgetStatus, RecurringBill
from ngkos_cli.exceptions import (
    BillNotFoundError,
    BudgetNotFoundError,
    DatabaseError,
    DuplicateRecordError,
)
from ngkos_cli.storage.sqlite.connection import SqliteConnectionManager
from ngkos_cli.storage.sqlite.mappers import row_to_budget_status, row_to_recurring_bill
from ngkos_cli.utils.dates import format_month_key

__all__ = ("SqliteBudgetStore",)


class SqliteBudgetStore:
    """SQLite store for monthly budgets and recurring bills."""

    def __init__(self, db: SqliteConnectionManager) -> None:
        self._db = db

    # ------------------------------------------------------------------
    # Budgets
    # ------------------------------------------------------------------

    def upsert_budget(self, category_id: int, month: str, limit_amount: int) -> BudgetStatus:
        """Create or update a monthly budget limit for a category."""
        with self._db.connection() as conn:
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
        with self._db.connection() as conn:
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
        with self._db.connection() as conn:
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
        return [row_to_budget_status(row) for row in rows]

    def get_budget_status(self, category_id: int, month: str) -> BudgetStatus | None:
        """Return budget status for a single category and month, if configured."""
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT budget_id, month, category_id, category_name,
                       limit_amount, spent_amount, remaining_amount, usage_percent
                FROM v_budget_status
                WHERE category_id = ? AND month = ?
                """,
                (category_id, month),
            ).fetchone()
        return None if row is None else row_to_budget_status(row)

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
            with self._db.connection() as conn:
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
        with self._db.connection() as conn:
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
        return [row_to_recurring_bill(row) for row in rows]

    def get_recurring_bill(self, bill_id: int) -> RecurringBill:
        """Fetch a recurring bill by ID."""
        with self._db.connection() as conn:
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
        return row_to_recurring_bill(row)

    def toggle_recurring_bill(self, bill_id: int) -> RecurringBill:
        """Toggle the `is_active` flag of a recurring bill."""
        with self._db.connection() as conn:
            cursor = conn.execute(
                "UPDATE recurring_bills "
                "SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END "
                "WHERE id = ?",
                (bill_id,),
            )
        if cursor.rowcount == 0:
            raise BillNotFoundError(f"Recurring bill #{bill_id} not found.")
        return self.get_recurring_bill(bill_id)

    def list_bill_payments_for_month(self, month: date | str) -> dict[int, tuple[int, int, date]]:
        """Map `recurring_bill_id` to `(transaction_id, total_paid, latest_date)` in a month."""
        month_key = month if isinstance(month, str) else format_month_key(month)
        with self._db.connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    recurring_bill_id,
                    MAX(id) AS latest_tx_id,
                    SUM(amount) AS total_paid,
                    MAX(transaction_date) AS latest_date
                FROM transactions
                WHERE recurring_bill_id IS NOT NULL
                  AND parent_transaction_id IS NULL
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
