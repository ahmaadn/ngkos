"""Ledger transaction and monthly cashflow summary service."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from datetime import date

from ngkos_cli.cli.parser import parse_amount, parse_date, parse_month
from ngkos_cli.config import CategoryType, TransactionType
from ngkos_cli.domain.models import (
    MonthlySummary,
    NewTransaction,
    Transaction,
    TransactionFilter,
)
from ngkos_cli.exceptions import InvalidInputError
from ngkos_cli.services.resolvers import EntityResolver
from ngkos_cli.storage.base import TransactionRepository
from ngkos_cli.utils.dates import (
    days_elapsed_in_month,
    format_month_key,
    start_of_month,
)

__all__ = ("LedgerService",)


class LedgerService:
    """Handles recording, updating, querying, and summarizing transactions."""

    def __init__(
        self,
        repo: TransactionRepository,
        resolver: EntityResolver,
        today_fn: Callable[[], date],
    ) -> None:
        self._repo = repo
        self._resolver = resolver
        self._today = today_fn

    def record_transaction(
        self,
        tx_type: TransactionType,
        amount: int | str,
        note: str,
        transaction_date: date | str = "",
        *,
        account: str | int | None = None,
        to_account: str | int | None = None,
        category: str | int | None = None,
        recurring_bill_id: int | None = None,
    ) -> Transaction:
        """Validate and persist a new income, expense, or transfer transaction."""
        cleaned_note = note.strip()
        if not cleaned_note:
            raise InvalidInputError("Catatan transaksi wajib diisi.")

        parsed_amount = parse_amount(amount)
        parsed_date = parse_date(transaction_date, self._today())
        source_account = self._resolver.resolve_account(account, active_only=True)

        if tx_type == "transfer":
            if to_account is None or not str(to_account).strip():
                raise InvalidInputError("Akun tujuan transfer wajib diisi.")
            dest_account = self._resolver.resolve_account(to_account, active_only=True)
            if dest_account.id == source_account.id:
                raise InvalidInputError("Akun asal dan akun tujuan tidak boleh sama.")
            payload = NewTransaction(
                type="transfer",
                amount=parsed_amount,
                account_id=source_account.id,
                to_account_id=dest_account.id,
                category_id=None,
                recurring_bill_id=None,
                note=cleaned_note,
                transaction_date=parsed_date,
            )
        else:
            if category is None or not str(category).strip():
                raise InvalidInputError("Kategori wajib diisi.")
            resolved_cat = self._resolver.resolve_category(category, tx_type, active_only=True)
            payload = NewTransaction(
                type=tx_type,
                amount=parsed_amount,
                account_id=source_account.id,
                to_account_id=None,
                category_id=resolved_cat.id,
                recurring_bill_id=recurring_bill_id,
                note=cleaned_note,
                transaction_date=parsed_date,
            )

        return self._repo.create_transaction(payload)

    def update_transaction(
        self,
        transaction_id: int,
        *,
        amount: int | str | None = None,
        note: str | None = None,
        transaction_date: date | str | None = None,
        category: str | int | None = None,
        account: str | int | None = None,
        to_account: str | int | None = None,
    ) -> Transaction:
        """Partially update an existing transaction while enforcing schema invariants."""
        existing = self._repo.get_transaction(transaction_id)

        new_amount = existing.amount if amount is None else parse_amount(amount)
        new_note = existing.note if note is None else note.strip()
        if not new_note:
            raise InvalidInputError("Catatan transaksi tidak boleh kosong.")

        new_date = (
            existing.transaction_date
            if transaction_date is None
            else parse_date(transaction_date, self._today())
        )
        new_account_id = (
            existing.account_id
            if account is None
            else self._resolver.resolve_account(account, active_only=True).id
        )

        if existing.type == "transfer":
            if category is not None:
                raise InvalidInputError("Transaksi transfer tidak memiliki kategori.")
            new_to_account_id = (
                existing.to_account_id
                if to_account is None
                else self._resolver.resolve_account(to_account, active_only=True).id
            )
            if new_to_account_id == new_account_id:
                raise InvalidInputError("Akun asal dan akun tujuan tidak boleh sama.")
            new_category_id = None
        else:
            if to_account is not None:
                raise InvalidInputError("Opsi akun tujuan hanya berlaku untuk transaksi transfer.")
            new_to_account_id = None
            new_category_id = (
                existing.category_id
                if category is None
                else self._resolver.resolve_category(category, existing.type, active_only=True).id
            )

        payload = NewTransaction(
            type=existing.type,
            amount=new_amount,
            account_id=new_account_id,
            to_account_id=new_to_account_id,
            category_id=new_category_id,
            recurring_bill_id=existing.recurring_bill_id,
            note=new_note,
            transaction_date=new_date,
        )
        return self._repo.update_transaction(transaction_id, payload)

    def delete_transaction(self, transaction_id: int) -> Transaction:
        """Delete a transaction by ID and return the deleted record."""
        return self._repo.delete_transaction(transaction_id)

    def get_transaction(self, transaction_id: int) -> Transaction:
        """Fetch a single transaction by ID."""
        return self._repo.get_transaction(transaction_id)

    def list_transactions(
        self,
        *,
        limit: int | None = None,
        date_from: str | date | None = None,
        date_to: str | date | None = None,
        search: str | None = None,
        category: str | None = None,
        account: str | None = None,
        transaction_type: TransactionType | None = None,
    ) -> list[Transaction]:
        """Filter transactions with flexible text/date/category/account criteria."""
        today = self._today()
        parsed_from = (
            None
            if date_from is None or str(date_from).strip() == ""
            else parse_date(date_from, today)
        )
        parsed_to = (
            None if date_to is None or str(date_to).strip() == "" else parse_date(date_to, today)
        )
        if parsed_from and parsed_to and parsed_from > parsed_to:
            raise InvalidInputError(
                "Tanggal awal (--from) tidak boleh lebih besar dari tanggal akhir (--to)."
            )

        cat_filter_type: CategoryType | None = (
            transaction_type if transaction_type in ("income", "expense") else None
        )
        category_ids: tuple[int, ...] = ()
        if category is not None and category.strip():
            category_ids = self._resolver.resolve_category_ids_for_filter(
                category, category_type=cat_filter_type
            )

        account_id: int | None = None
        if account is not None and account.strip():
            account_id = self._resolver.resolve_account(account, active_only=False).id

        if limit is not None and limit <= 0:
            raise InvalidInputError("Limit harus lebih dari 0.")

        return self._repo.list_transactions(
            TransactionFilter(
                limit=limit,
                date_from=parsed_from,
                date_to=parsed_to,
                search=search.strip() if search else None,
                category_ids=category_ids,
                account_id=account_id,
                transaction_type=transaction_type,
            )
        )

    def list_month_transactions(self, month: date | str | None = None) -> list[Transaction]:
        """List all transactions for the specified month (defaults to current month)."""
        target_month = parse_month(month, self._today())
        return self._repo.list_transactions_by_month(target_month)

    def get_monthly_summary(self, month: date | str | None = None) -> MonthlySummary:
        """Compute complete cashflow, category, balance, and budget summary for a month."""
        target_month = parse_month(month, self._today())
        first_day = start_of_month(target_month)
        month_key = format_month_key(first_day)

        transactions = self._repo.list_transactions_by_month(first_day)
        opening_balance = self._repo.balance_before(first_day)
        account_balances = tuple(self._repo.list_account_balances(active_only=True))
        budget_statuses = tuple(self._repo.list_budget_status(month_key))

        expense_totals: defaultdict[str, int] = defaultdict(int)
        income_totals: defaultdict[str, int] = defaultdict(int)
        total_income = 0
        total_expense = 0

        for item in transactions:
            cat_label = item.category_name or "Lain-lain"
            if item.type == "income":
                total_income += item.amount
                income_totals[cat_label] += item.amount
            elif item.type == "expense":
                total_expense += item.amount
                expense_totals[cat_label] += item.amount

        elapsed_days = days_elapsed_in_month(first_day, self._today())
        return MonthlySummary(
            month=first_day,
            opening_balance=opening_balance,
            total_income=total_income,
            total_expense=total_expense,
            expense_by_category=tuple(
                sorted(expense_totals.items(), key=lambda pair: (-pair[1], pair[0]))
            ),
            income_by_category=tuple(
                sorted(income_totals.items(), key=lambda pair: (-pair[1], pair[0]))
            ),
            daily_average_expense=total_expense // elapsed_days,
            account_balances=account_balances,
            budget_statuses=budget_statuses,
        )
