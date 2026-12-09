"""Budget and recurring bill management service."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from ngkos_cli.cli.parser import (
    parse_amount,
    parse_date,
    parse_due_day,
    parse_month,
)
from ngkos_cli.domain.models import (
    BudgetStatus,
    Category,
    NewTransaction,
    RecurringBill,
    RecurringBillStatus,
    Transaction,
)
from ngkos_cli.exceptions import InvalidInputError
from ngkos_cli.services.resolvers import EntityResolver
from ngkos_cli.storage.base import TransactionRepository
from ngkos_cli.utils.dates import format_month_key

__all__ = ("BudgetService",)


class BudgetService:
    """Handles monthly category budgets and recurring monthly bills."""

    def __init__(
        self,
        repo: TransactionRepository,
        resolver: EntityResolver,
        today_fn: Callable[[], date],
    ) -> None:
        self._repo = repo
        self._resolver = resolver
        self._today = today_fn

    def get_budget_alert(
        self, category_id: int | None, transaction_date: date
    ) -> BudgetStatus | None:
        """Return budget status if an expense category has a budget for that month."""
        if category_id is None:
            return None
        return self._repo.get_budget_status(category_id, format_month_key(transaction_date))

    def set_budget(
        self,
        category: str | int,
        limit_amount: int | str,
        month: date | str | None = None,
    ) -> BudgetStatus:
        """Set or update a monthly budget for an expense category."""
        resolved_cat = self._resolver.resolve_category(category, "expense", active_only=True)
        parsed_limit = parse_amount(limit_amount)
        target_month = parse_month(month, self._today())
        return self._repo.upsert_budget(
            resolved_cat.id, format_month_key(target_month), parsed_limit
        )

    def list_budget_statuses(self, month: date | str | None = None) -> list[BudgetStatus]:
        """List budget usage statuses for a month (defaults to current month)."""
        target_month = parse_month(month, self._today())
        return self._repo.list_budget_status(format_month_key(target_month))

    def remove_budget(
        self,
        category: str | int,
        month: date | str | None = None,
    ) -> Category:
        """Remove a monthly budget for an expense category and return the category."""
        resolved_cat = self._resolver.resolve_category(category, "expense", active_only=False)
        target_month = parse_month(month, self._today())
        self._repo.delete_budget(resolved_cat.id, format_month_key(target_month))
        return resolved_cat

    def add_recurring_bill(
        self,
        name: str,
        amount: int | str,
        category: str | int,
        due_day: int | str,
        default_account: str | int | None = None,
    ) -> RecurringBill:
        """Create a new monthly recurring bill template."""
        cleaned_name = name.strip()
        if not cleaned_name:
            raise InvalidInputError("Nama tagihan tidak boleh kosong.")
        parsed_amount = parse_amount(amount)
        parsed_due = parse_due_day(due_day)
        resolved_cat = self._resolver.resolve_category(category, "expense", active_only=True)
        default_acc_id = (
            None
            if default_account is None or not str(default_account).strip()
            else self._resolver.resolve_account(default_account, active_only=True).id
        )
        return self._repo.create_recurring_bill(
            cleaned_name,
            parsed_amount,
            resolved_cat.id,
            parsed_due,
            default_acc_id,
        )

    def list_recurring_bills(
        self,
        month: date | str | None = None,
        *,
        include_inactive: bool = False,
    ) -> list[RecurringBillStatus]:
        """List recurring bills with payment status for the specified month."""
        target_month = parse_month(month, self._today())
        month_key = format_month_key(target_month)
        bills = self._repo.list_recurring_bills(active_only=not include_inactive)
        payments = self._repo.list_bill_payments_for_month(month_key)

        result: list[RecurringBillStatus] = []
        for bill in bills:
            payment = payments.get(bill.id)
            if payment is None:
                result.append(
                    RecurringBillStatus(
                        bill=bill,
                        month=month_key,
                        is_paid=False,
                    )
                )
            else:
                tx_id, paid_amount, paid_date = payment
                result.append(
                    RecurringBillStatus(
                        bill=bill,
                        month=month_key,
                        is_paid=True,
                        paid_amount=paid_amount,
                        paid_date=paid_date,
                        transaction_id=tx_id,
                    )
                )
        return result

    def pay_recurring_bill(
        self,
        identifier: str | int,
        note: str,
        transaction_date: date | str = "",
        *,
        account: str | int | None = None,
        amount: int | str | None = None,
    ) -> Transaction:
        """Record an expense transaction paying a recurring bill."""
        bill = self._resolver.resolve_bill(identifier, active_only=False)
        if not bill.is_active:
            raise InvalidInputError(
                f"Tagihan '{bill.name}' sedang nonaktif. Aktifkan dulu sebelum membayar."
            )

        cleaned_note = note.strip()
        if not cleaned_note:
            raise InvalidInputError("Catatan pembayaran tagihan wajib diisi.")

        parsed_amount = bill.amount if amount is None else parse_amount(amount)
        parsed_date = parse_date(transaction_date, self._today())

        if account is not None and str(account).strip():
            resolved_acc = self._resolver.resolve_account(account, active_only=True)
        elif bill.default_account_id is not None:
            resolved_acc = self._resolver.resolve_account(bill.default_account_id, active_only=True)
        else:
            resolved_acc = self._resolver.resolve_account(None, active_only=True)

        payload = NewTransaction(
            type="expense",
            amount=parsed_amount,
            account_id=resolved_acc.id,
            to_account_id=None,
            category_id=bill.category_id,
            recurring_bill_id=bill.id,
            note=cleaned_note,
            transaction_date=parsed_date,
        )
        return self._repo.create_transaction(payload)

    def toggle_recurring_bill(self, identifier: str | int) -> RecurringBill:
        """Toggle active status of a recurring bill."""
        bill = self._resolver.resolve_bill(identifier, active_only=False)
        return self._repo.toggle_recurring_bill(bill.id)
