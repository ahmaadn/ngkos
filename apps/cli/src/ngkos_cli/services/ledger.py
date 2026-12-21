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
from ngkos_cli.exceptions import InvalidInputError, ParentAmountExceededError
from ngkos_cli.services.resolvers import EntityResolver
from ngkos_cli.storage.base import TransactionRepository
from ngkos_cli.utils.dates import (
    days_elapsed_in_month,
    format_month_key,
    start_of_month,
)
from ngkos_cli.utils.formatting import format_rupiah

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
        parent_transaction_id: int | None = None,
        raise_parent: bool = False,
    ) -> Transaction:
        """Validate and persist a new income, expense, transfer, or detail transaction.

        When ``parent_transaction_id`` is provided, creates an expense detail row
        locked to the parent's account and date. If total child amounts exceed the
        parent amount and ``raise_parent`` is False, raises
        ``ParentAmountExceededError``.
        """
        cleaned_note = note.strip()
        if not cleaned_note:
            raise InvalidInputError("Catatan transaksi wajib diisi.")

        parsed_amount = parse_amount(amount)

        if parent_transaction_id is not None:
            if tx_type != "expense":
                raise InvalidInputError(
                    "Hanya transaksi pengeluaran yang dapat menjadi detail transaksi."
                )
            if to_account is not None and str(to_account).strip():
                raise InvalidInputError("Opsi akun tujuan hanya berlaku untuk transaksi transfer.")
            if recurring_bill_id is not None:
                raise InvalidInputError("Transaksi detail tidak boleh terhubung ke tagihan rutin.")
            if category is None or not str(category).strip():
                raise InvalidInputError("Kategori wajib diisi.")

            parent = self._repo.get_transaction(parent_transaction_id)
            if parent.type != "expense":
                raise InvalidInputError("Transaksi induk harus bertipe pengeluaran.")
            if parent.parent_transaction_id is not None:
                raise InvalidInputError(
                    "Detail transaksi tidak dapat memiliki sub-detail (maksimal 1 level)."
                )

            if account is not None and str(account).strip():
                requested_account = self._resolver.resolve_account(account, active_only=False)
                if requested_account.id != parent.account_id:
                    raise InvalidInputError(
                        "Akun detail harus mengikuti transaksi induk. "
                        "Ubah akun pada transaksi induk jika diperlukan."
                    )

            if isinstance(transaction_date, date):
                if transaction_date != parent.transaction_date:
                    raise InvalidInputError(
                        "Tanggal detail harus mengikuti transaksi induk. "
                        "Ubah tanggal pada transaksi induk jika diperlukan."
                    )
            elif str(transaction_date).strip():
                requested_date = parse_date(transaction_date, self._today())
                if requested_date != parent.transaction_date:
                    raise InvalidInputError(
                        "Tanggal detail harus mengikuti transaksi induk. "
                        "Ubah tanggal pada transaksi induk jika diperlukan."
                    )

            resolved_cat = self._resolver.resolve_category(category, "expense", active_only=True)
            payload = NewTransaction(
                type="expense",
                amount=parsed_amount,
                account_id=parent.account_id,
                to_account_id=None,
                category_id=resolved_cat.id,
                recurring_bill_id=None,
                parent_transaction_id=parent.id,
                note=cleaned_note,
                transaction_date=parent.transaction_date,
            )
            new_allocated = parent.allocated_amount + parsed_amount
            if new_allocated > parent.amount:
                if not raise_parent:
                    raise ParentAmountExceededError(parent.id, parent.amount, new_allocated)
                return self._repo.create_detail_and_raise_parent(payload, new_allocated)
            return self._repo.create_transaction(payload)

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
        raise_parent: bool = False,
    ) -> Transaction:
        """Partially update an existing transaction while enforcing schema invariants.

        Editing a parent expense automatically syncs account and date changes to
        all child detail rows and rejects lowering the amount below the sum of
        existing details. Editing a child detail keeps account and date locked to
        the parent and raises ``ParentAmountExceededError`` on over-allocation
        unless ``raise_parent`` is True.
        """
        existing = self._repo.get_transaction(transaction_id)

        new_amount = existing.amount if amount is None else parse_amount(amount)
        new_note = existing.note if note is None else note.strip()
        if not new_note:
            raise InvalidInputError("Catatan transaksi tidak boleh kosong.")

        if existing.parent_transaction_id is not None:
            if to_account is not None:
                raise InvalidInputError("Opsi akun tujuan hanya berlaku untuk transaksi transfer.")
            if account is not None:
                requested_account = self._resolver.resolve_account(account, active_only=False)
                if requested_account.id != existing.account_id:
                    raise InvalidInputError(
                        "Akun detail terkunci mengikuti transaksi induk. "
                        "Ubah akun pada transaksi induk."
                    )
            if transaction_date is not None:
                requested_date = parse_date(transaction_date, self._today())
                if requested_date != existing.transaction_date:
                    raise InvalidInputError(
                        "Tanggal detail terkunci mengikuti transaksi induk. "
                        "Ubah tanggal pada transaksi induk."
                    )

            new_category_id = (
                existing.category_id
                if category is None
                else self._resolver.resolve_category(category, "expense", active_only=True).id
            )
            parent = self._repo.get_transaction(existing.parent_transaction_id)
            payload = NewTransaction(
                type="expense",
                amount=new_amount,
                account_id=parent.account_id,
                to_account_id=None,
                category_id=new_category_id,
                recurring_bill_id=None,
                parent_transaction_id=parent.id,
                note=new_note,
                transaction_date=parent.transaction_date,
            )
            new_allocated = (parent.allocated_amount - existing.amount) + new_amount
            if new_allocated > parent.amount:
                if not raise_parent:
                    raise ParentAmountExceededError(parent.id, parent.amount, new_allocated)
                return self._repo.update_detail_and_raise_parent(
                    transaction_id, payload, parent.id, new_allocated
                )
            return self._repo.update_transaction(transaction_id, payload)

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

        if existing.has_details and new_amount < existing.allocated_amount:
            raise InvalidInputError(
                "Nominal induk tidak boleh lebih kecil dari total detail saat ini "
                f"({format_rupiah(existing.allocated_amount)})."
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
        if existing.has_details and (
            new_account_id != existing.account_id or new_date != existing.transaction_date
        ):
            return self._repo.update_parent_with_sync(transaction_id, payload)
        return self._repo.update_transaction(transaction_id, payload)

    def delete_transaction(self, transaction_id: int) -> Transaction:
        """Delete a transaction by ID and return the deleted record."""
        return self._repo.delete_transaction(transaction_id)

    def get_transaction(self, transaction_id: int) -> Transaction:
        """Fetch a single transaction by ID."""
        return self._repo.get_transaction(transaction_id)

    def list_transaction_children(self, parent_id: int) -> list[Transaction]:
        """Return child detail transactions belonging to a top-level expense."""
        parent = self._repo.get_transaction(parent_id)
        if parent.parent_transaction_id is not None:
            raise InvalidInputError(f"Transaksi #{parent_id} adalah detail, bukan transaksi induk.")
        if parent.type != "expense":
            raise InvalidInputError("Detail transaksi hanya tersedia untuk transaksi pengeluaran.")
        return self._repo.list_transaction_children(parent_id)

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
        include_children: bool = False,
        parent_transaction_id: int | None = None,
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
                include_children=include_children,
                parent_transaction_id=parent_transaction_id,
            )
        )

    def list_month_transactions(self, month: date | str | None = None) -> list[Transaction]:
        """List all top-level transactions for the specified month (defaults to current month)."""
        target_month = parse_month(month, self._today())
        return self._repo.list_transactions_by_month(target_month)

    def get_monthly_summary(self, month: date | str | None = None) -> MonthlySummary:
        """Compute complete cashflow, category, balance, and budget summary for a month."""
        target_month = parse_month(month, self._today())
        first_day = start_of_month(target_month)
        month_key = format_month_key(first_day)

        transactions = self._repo.list_effective_transactions_by_month(first_day)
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
