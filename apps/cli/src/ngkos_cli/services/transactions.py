"""Application service layer coordinating business rules and repository access."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from datetime import date
from pathlib import Path

from ngkos_cli import config
from ngkos_cli.cli.parser import (
    parse_amount,
    parse_date,
    parse_due_day,
    parse_month,
    resolve_named_item,
)
from ngkos_cli.config import (
    AccountType,
    CategoryType,
    PlanPriority,
    PlanStatus,
    TransactionType,
)
from ngkos_cli.domain.models import (
    Account,
    AccountBalance,
    BudgetStatus,
    Category,
    MonthlySummary,
    NewPlan,
    NewTransaction,
    Plan,
    PlanFilter,
    PlanGroup,
    PlanGroupSummary,
    PlanLink,
    RecurringBill,
    RecurringBillStatus,
    Transaction,
    TransactionFilter,
)
from ngkos_cli.exceptions import InvalidInputError
from ngkos_cli.storage.base import TransactionRepository
from ngkos_cli.storage.sqlite import SqliteRepository
from ngkos_cli.utils.dates import (
    days_elapsed_in_month,
    format_month_key,
    start_of_month,
)


class ServiceNgkos:
    """High-level application operations over `TransactionRepository`."""

    def __init__(
        self,
        repo: TransactionRepository,
        time: Callable[[], date] = date.today,
    ) -> None:
        self.repo = repo
        self.time = time

    @classmethod
    def new(
        cls,
        db_path: Path | str | None = None,
        time: Callable[[], date] = date.today,
    ) -> ServiceNgkos:
        """Create a service instance backed by a resolved SQLite repository."""
        return cls(SqliteRepository(db_path), time=time)

    @property
    def db_path(self) -> Path:
        """Return the active SQLite database path."""
        return self.repo.db_path

    def today(self) -> date:
        """Return the current date from the injected clock."""
        return self.time()

    def close(self) -> None:
        """Release repository resources."""
        self.repo.close()

    def reset_all_data(self) -> None:
        """Delete all data across all tables without re-seeding."""
        self.repo.reset_all_data()

    # ------------------------------------------------------------------
    # Resolution helpers
    # ------------------------------------------------------------------

    def resolve_account(
        self,
        query: str | int | None,
        *,
        active_only: bool = True,
        allow_id: bool = True,
    ) -> Account:
        """Resolve an account by ID or fuzzy name, defaulting to `Tunai` when None."""
        accounts = self.repo.list_accounts(active_only=active_only)
        if not accounts:
            raise InvalidInputError("Belum ada akun yang aktif.")

        if query is None or not str(query).strip():
            for acc in accounts:
                if acc.name.lower() == config.DEFAULT_ACCOUNT_NAME.lower():
                    return acc
            return accounts[0]

        try:
            return resolve_named_item(
                query,
                accounts,
                get_id=lambda item: item.id,
                get_name=lambda item: item.name,
                entity_label="Akun",
                allow_id=allow_id,
            )
        except InvalidInputError:
            if active_only:
                all_accounts = self.repo.list_accounts(active_only=False)
                inactive = [a for a in all_accounts if not a.is_active]
                if inactive:
                    try:
                        matched = resolve_named_item(
                            query,
                            inactive,
                            get_id=lambda item: item.id,
                            get_name=lambda item: item.name,
                            entity_label="Akun",
                            allow_id=allow_id,
                        )
                    except InvalidInputError:
                        pass
                    else:
                        raise InvalidInputError(
                            f"Akun '{matched.name}' sedang nonaktif. Aktifkan dulu dengan 'ngkos akun toggle {matched.name}'."
                        )
            raise

    def resolve_category(
        self,
        query: str | int,
        category_type: CategoryType,
        *,
        active_only: bool = True,
        allow_id: bool = True,
    ) -> Category:
        """Resolve a category within `category_type` by ID or fuzzy name."""
        categories = self.repo.list_categories(
            category_type=category_type, active_only=active_only
        )
        if not categories:
            raise InvalidInputError(
                f"Belum ada kategori aktif untuk tipe '{category_type}'."
            )

        try:
            return resolve_named_item(
                query,
                categories,
                get_id=lambda item: item.id,
                get_name=lambda item: item.name,
                entity_label=f"Kategori ({category_type})",
                allow_id=allow_id,
            )
        except InvalidInputError:
            if active_only:
                inactive = [
                    c
                    for c in self.repo.list_categories(
                        category_type=category_type, active_only=False
                    )
                    if not c.is_active
                ]
                if inactive:
                    try:
                        matched = resolve_named_item(
                            query,
                            inactive,
                            get_id=lambda item: item.id,
                            get_name=lambda item: item.name,
                            entity_label=f"Kategori ({category_type})",
                            allow_id=allow_id,
                        )
                    except InvalidInputError:
                        pass
                    else:
                        raise InvalidInputError(
                            f"Kategori '{matched.name}' sedang nonaktif."
                        )
            raise

    def resolve_category_ids_for_filter(
        self,
        query: str,
        category_type: CategoryType | None = None,
    ) -> tuple[int, ...]:
        """Resolve matching category IDs across active and inactive categories for filters."""
        all_categories = self.repo.list_categories(
            category_type=category_type, active_only=False
        )
        if not all_categories:
            raise InvalidInputError("Belum ada kategori yang terdaftar.")

        key = query.strip().lower()
        if not key:
            raise InvalidInputError("Filter kategori tidak boleh kosong.")

        id_token = key[1:] if key.startswith("#") else key
        if id_token.isdigit():
            target_id = int(id_token)
            for cat in all_categories:
                if cat.id == target_id:
                    return (cat.id,)

        for matcher in (
            lambda name: name.lower() == key,
            lambda name: name.lower().startswith(key),
            lambda name: key in name.lower(),
        ):
            matches = [cat for cat in all_categories if matcher(cat.name)]
            if matches:
                unique_names = {cat.name.lower() for cat in matches}
                if len(unique_names) > 1:
                    names = ", ".join(f"{c.name} ({c.type})" for c in matches)
                    raise InvalidInputError(f"Kategori '{query}' ambigu ({names}).")
                return tuple(cat.id for cat in matches)

        available = ", ".join(sorted({c.name for c in all_categories}))
        raise InvalidInputError(
            f"Kategori '{query}' tidak ditemukan. Pilihan: {available}"
        )

    def resolve_bill(
        self, query: str | int, *, active_only: bool = False
    ) -> RecurringBill:
        """Resolve a recurring bill by ID or fuzzy name."""
        bills = self.repo.list_recurring_bills(active_only=active_only)
        if not bills:
            raise InvalidInputError("Belum ada tagihan rutin yang terdaftar.")
        return resolve_named_item(
            query,
            bills,
            get_id=lambda item: item.id,
            get_name=lambda item: item.name,
            entity_label="Tagihan",
            allow_id=True,
        )

    # ------------------------------------------------------------------
    # Transactions
    # ------------------------------------------------------------------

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
        parsed_date = parse_date(transaction_date, self.today())
        source_account = self.resolve_account(account, active_only=True)

        if tx_type == "transfer":
            if to_account is None or not str(to_account).strip():
                raise InvalidInputError("Akun tujuan transfer wajib diisi.")
            dest_account = self.resolve_account(to_account, active_only=True)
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
            resolved_cat = self.resolve_category(
                category, tx_type, active_only=True
            )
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

        return self.repo.create_transaction(payload)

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
        existing = self.repo.get_transaction(transaction_id)

        new_amount = (
            existing.amount if amount is None else parse_amount(amount)
        )
        new_note = existing.note if note is None else note.strip()
        if not new_note:
            raise InvalidInputError("Catatan transaksi tidak boleh kosong.")

        new_date = (
            existing.transaction_date
            if transaction_date is None
            else parse_date(transaction_date, self.today())
        )
        new_account_id = (
            existing.account_id
            if account is None
            else self.resolve_account(account, active_only=True).id
        )

        if existing.type == "transfer":
            if category is not None:
                raise InvalidInputError("Transaksi transfer tidak memiliki kategori.")
            new_to_account_id = (
                existing.to_account_id
                if to_account is None
                else self.resolve_account(to_account, active_only=True).id
            )
            if new_to_account_id == new_account_id:
                raise InvalidInputError("Akun asal dan akun tujuan tidak boleh sama.")
            new_category_id = None
        else:
            if to_account is not None:
                raise InvalidInputError(
                    "Opsi akun tujuan hanya berlaku untuk transaksi transfer."
                )
            new_to_account_id = None
            new_category_id = (
                existing.category_id
                if category is None
                else self.resolve_category(
                    category, existing.type, active_only=True
                ).id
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
        return self.repo.update_transaction(transaction_id, payload)

    def delete_transaction(self, transaction_id: int) -> Transaction:
        """Delete a transaction by ID and return the deleted record."""
        return self.repo.delete_transaction(transaction_id)

    def get_transaction(self, transaction_id: int) -> Transaction:
        """Fetch a single transaction by ID."""
        return self.repo.get_transaction(transaction_id)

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
        today = self.today()
        parsed_from = (
            None
            if date_from is None or str(date_from).strip() == ""
            else parse_date(date_from, today)
        )
        parsed_to = (
            None
            if date_to is None or str(date_to).strip() == ""
            else parse_date(date_to, today)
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
            category_ids = self.resolve_category_ids_for_filter(
                category, category_type=cat_filter_type
            )

        account_id: int | None = None
        if account is not None and account.strip():
            account_id = self.resolve_account(account, active_only=False).id

        if limit is not None and limit <= 0:
            raise InvalidInputError("Limit harus lebih dari 0.")

        return self.repo.list_transactions(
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
        target_month = parse_month(month, self.today())
        return self.repo.list_transactions_by_month(target_month)

    # ------------------------------------------------------------------
    # Balances & Monthly Analytics
    # ------------------------------------------------------------------

    def get_account_balances(self, *, include_inactive: bool = False) -> list[AccountBalance]:
        """Return account balances (active accounts by default)."""
        return self.repo.list_account_balances(active_only=not include_inactive)

    def get_total_balance(self) -> int:
        """Sum current balances across all active accounts."""
        return sum(acc.current_balance for acc in self.repo.list_account_balances(active_only=True))

    def get_monthly_summary(self, month: date | str | None = None) -> MonthlySummary:
        """Compute complete cashflow, category, balance, and budget summary for a month."""
        target_month = parse_month(month, self.today())
        first_day = start_of_month(target_month)
        month_key = format_month_key(first_day)

        transactions = self.repo.list_transactions_by_month(first_day)
        opening_balance = self.repo.balance_before(first_day)
        account_balances = tuple(self.repo.list_account_balances(active_only=True))
        budget_statuses = tuple(self.repo.list_budget_status(month_key))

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

        elapsed_days = days_elapsed_in_month(first_day, self.today())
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

    def get_budget_alert(
        self, category_id: int | None, transaction_date: date
    ) -> BudgetStatus | None:
        """Return budget status if an expense category has a budget for that month."""
        if category_id is None:
            return None
        return self.repo.get_budget_status(category_id, format_month_key(transaction_date))

    # ------------------------------------------------------------------
    # Budgets
    # ------------------------------------------------------------------

    def set_budget(
        self,
        category: str | int,
        limit_amount: int | str,
        month: date | str | None = None,
    ) -> BudgetStatus:
        """Set or update a monthly budget for an expense category."""
        resolved_cat = self.resolve_category(category, "expense", active_only=True)
        parsed_limit = parse_amount(limit_amount)
        target_month = parse_month(month, self.today())
        return self.repo.upsert_budget(
            resolved_cat.id, format_month_key(target_month), parsed_limit
        )

    def list_budget_statuses(
        self, month: date | str | None = None
    ) -> list[BudgetStatus]:
        """List budget usage statuses for a month (defaults to current month)."""
        target_month = parse_month(month, self.today())
        return self.repo.list_budget_status(format_month_key(target_month))

    def remove_budget(
        self,
        category: str | int,
        month: date | str | None = None,
    ) -> Category:
        """Remove a monthly budget for an expense category and return the category."""
        resolved_cat = self.resolve_category(category, "expense", active_only=False)
        target_month = parse_month(month, self.today())
        self.repo.delete_budget(resolved_cat.id, format_month_key(target_month))
        return resolved_cat

    # ------------------------------------------------------------------
    # Recurring Bills
    # ------------------------------------------------------------------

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
        resolved_cat = self.resolve_category(category, "expense", active_only=True)
        default_acc_id = (
            None
            if default_account is None or not str(default_account).strip()
            else self.resolve_account(default_account, active_only=True).id
        )
        return self.repo.create_recurring_bill(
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
        target_month = parse_month(month, self.today())
        month_key = format_month_key(target_month)
        bills = self.repo.list_recurring_bills(active_only=not include_inactive)
        payments = self.repo.list_bill_payments_for_month(month_key)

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
        bill = self.resolve_bill(identifier, active_only=False)
        if not bill.is_active:
            raise InvalidInputError(
                f"Tagihan '{bill.name}' sedang nonaktif. Aktifkan dulu sebelum membayar."
            )

        cleaned_note = note.strip()
        if not cleaned_note:
            raise InvalidInputError("Catatan pembayaran tagihan wajib diisi.")

        parsed_amount = bill.amount if amount is None else parse_amount(amount)
        parsed_date = parse_date(transaction_date, self.today())

        if account is not None and str(account).strip():
            resolved_acc = self.resolve_account(account, active_only=True)
        elif bill.default_account_id is not None:
            resolved_acc = self.resolve_account(
                bill.default_account_id, active_only=True
            )
        else:
            resolved_acc = self.resolve_account(None, active_only=True)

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
        return self.repo.create_transaction(payload)

    def toggle_recurring_bill(self, identifier: str | int) -> RecurringBill:
        """Toggle active status of a recurring bill."""
        bill = self.resolve_bill(identifier, active_only=False)
        return self.repo.toggle_recurring_bill(bill.id)

    # ------------------------------------------------------------------
    # Master Data: Accounts & Categories
    # ------------------------------------------------------------------

    def add_account(
        self,
        name: str,
        account_type: AccountType,
        initial_balance: int | str = 0,
    ) -> Account:
        """Create a new account."""
        cleaned_name = name.strip()
        if not cleaned_name:
            raise InvalidInputError("Nama akun tidak boleh kosong.")
        if account_type not in config.ACCOUNT_TYPES:
            raise InvalidInputError(
                f"Tipe akun '{account_type}' tidak valid. Pilihan: {', '.join(config.ACCOUNT_TYPES)}"
            )
        parsed_balance = parse_amount(
            initial_balance, allow_zero=True, allow_negative=True
        )
        return self.repo.create_account(cleaned_name, account_type, parsed_balance)

    def list_accounts(self, *, include_inactive: bool = False) -> list[AccountBalance]:
        """List accounts with current balances."""
        return self.repo.list_account_balances(active_only=not include_inactive)

    def toggle_account(self, identifier: str | int) -> Account:
        """Toggle active status of an account."""
        acc = self.resolve_account(identifier, active_only=False)
        return self.repo.toggle_account(acc.id)

    def add_category(
        self, name: str, category_type: CategoryType
    ) -> Category:
        """Create a new income or expense category."""
        cleaned_name = name.strip()
        if not cleaned_name:
            raise InvalidInputError("Nama kategori tidak boleh kosong.")
        if category_type not in config.CATEGORY_TYPES:
            raise InvalidInputError(
                f"Tipe kategori '{category_type}' tidak valid. Pilihan: {', '.join(config.CATEGORY_TYPES)}"
            )
        return self.repo.create_category(cleaned_name, category_type)

    def list_categories(
        self,
        category_type: CategoryType | None = None,
        *,
        include_inactive: bool = False,
    ) -> list[Category]:
        """List categories optionally filtered by type and active flag."""
        if category_type is not None and category_type not in config.CATEGORY_TYPES:
            raise InvalidInputError(
                f"Tipe kategori '{category_type}' tidak valid. Pilihan: {', '.join(config.CATEGORY_TYPES)}"
            )
        return self.repo.list_categories(
            category_type=category_type, active_only=not include_inactive
        )

    def toggle_category(
        self,
        identifier: str | int,
        category_type: CategoryType | None = None,
    ) -> Category:
        """Toggle active status of a category."""
        categories = self.repo.list_categories(
            category_type=category_type, active_only=False
        )
        if not categories:
            raise InvalidInputError("Belum ada kategori yang terdaftar.")
        cat = resolve_named_item(
            identifier,
            categories,
            get_id=lambda item: item.id,
            get_name=lambda item: item.name,
            entity_label="Kategori",
            allow_id=True,
        )
        return self.repo.toggle_category(cat.id)

    # ------------------------------------------------------------------
    # Future Purchase Plans (Groups, Plans, Purchase Links)
    # ------------------------------------------------------------------

    def resolve_plan_group(
        self,
        query: str | int | None,
        *,
        include_archived: bool = False,
        allow_none_fallback: bool = True,
    ) -> PlanGroup | None:
        """Resolve a plan group by ID or fuzzy name, defaulting to `Umum` when None."""
        groups = self.repo.list_plan_groups(include_archived=include_archived)
        if not groups:
            if allow_none_fallback and (query is None or not str(query).strip()):
                return None
            raise InvalidInputError("Belum ada grup plan yang tersedia.")

        if query is None or not str(query).strip():
            for grp in groups:
                if grp.name.lower() == config.DEFAULT_PLAN_GROUP_NAME.lower():
                    return grp
            return groups[0]

        return resolve_named_item(
            query,
            groups,
            get_id=lambda item: item.id,
            get_name=lambda item: item.name,
            entity_label="Grup plan",
            allow_id=True,
        )

    def resolve_plan(self, query: str | int) -> Plan:
        """Resolve a purchase plan by ID or fuzzy name."""
        plans = self.repo.list_plans(PlanFilter(include_archived_groups=True))
        if not plans:
            raise InvalidInputError("Belum ada plan pembelian yang terdaftar.")
        return resolve_named_item(
            query,
            plans,
            get_id=lambda item: item.id,
            get_name=lambda item: item.name,
            entity_label="Plan",
            allow_id=True,
        )

    def list_plan_groups(
        self, *, include_archived: bool = False
    ) -> list[PlanGroup]:
        """List plan groups."""
        return self.repo.list_plan_groups(include_archived=include_archived)

    def list_plan_group_summaries(
        self, *, include_archived: bool = False
    ) -> list[PlanGroupSummary]:
        """List plan groups with item counts and budget summary totals."""
        return self.repo.list_plan_group_summaries(include_archived=include_archived)

    def add_plan_group(
        self,
        name: str,
        *,
        description: str = "",
        target_month: date | str | None = None,
        sort_order: int | str = 0,
    ) -> PlanGroup:
        """Create a new purchase plan group."""
        cleaned_name = name.strip()
        if not cleaned_name:
            raise InvalidInputError("Nama grup plan tidak boleh kosong.")
        parsed_month = (
            None
            if target_month is None or not str(target_month).strip()
            else format_month_key(parse_month(target_month, self.today()))
        )
        try:
            parsed_order = int(str(sort_order).strip() or "0")
        except ValueError as err:
            raise InvalidInputError("Urutan grup harus berupa angka.") from err
        return self.repo.create_plan_group(
            cleaned_name,
            description=description,
            target_month=parsed_month,
            sort_order=parsed_order,
        )

    def update_plan_group(
        self,
        identifier: str | int,
        *,
        name: str | None = None,
        description: str | None = None,
        target_month: date | str | None = None,
        clear_target_month: bool = False,
        sort_order: int | str | None = None,
    ) -> PlanGroup:
        """Update an existing purchase plan group."""
        existing = self.resolve_plan_group(
            identifier, include_archived=True, allow_none_fallback=False
        )
        assert existing is not None
        new_name = existing.name if name is None else name.strip()
        if not new_name:
            raise InvalidInputError("Nama grup plan tidak boleh kosong.")
        new_desc = existing.description if description is None else description.strip()
        if clear_target_month:
            new_month = None
        elif target_month is None:
            new_month = existing.target_month
        elif not str(target_month).strip():
            new_month = None
        else:
            new_month = format_month_key(parse_month(target_month, self.today()))

        if sort_order is None:
            new_order = existing.sort_order
        else:
            try:
                new_order = int(str(sort_order).strip() or "0")
            except ValueError as err:
                raise InvalidInputError("Urutan grup harus berupa angka.") from err

        return self.repo.update_plan_group(
            existing.id,
            name=new_name,
            description=new_desc,
            target_month=new_month,
            sort_order=new_order,
        )

    def toggle_plan_group_archive(self, identifier: str | int) -> PlanGroup:
        """Archive or unarchive a plan group."""
        existing = self.resolve_plan_group(
            identifier, include_archived=True, allow_none_fallback=False
        )
        assert existing is not None
        return self.repo.toggle_plan_group_archive(existing.id)

    def delete_plan_group(self, identifier: str | int) -> PlanGroup:
        """Delete a plan group."""
        existing = self.resolve_plan_group(
            identifier, include_archived=True, allow_none_fallback=False
        )
        assert existing is not None
        return self.repo.delete_plan_group(existing.id)

    def _parse_plan_quantity(self, raw_qty: int | str | None) -> int:
        if raw_qty is None or str(raw_qty).strip() == "":
            return 1
        try:
            qty = int(raw_qty)
        except (TypeError, ValueError) as err:
            raise InvalidInputError("Jumlah barang (qty) harus angka >= 1.") from err
        if qty < 1:
            raise InvalidInputError("Jumlah barang (qty) minimal 1.")
        return qty

    def _parse_budget_range(
        self,
        min_budget: int | str | None,
        max_budget: int | str | None,
    ) -> tuple[int, int | None]:
        parsed_min = (
            0
            if min_budget is None or str(min_budget).strip() == ""
            else parse_amount(min_budget, allow_zero=True)
        )
        parsed_max = (
            None
            if max_budget is None or str(max_budget).strip() == ""
            else parse_amount(max_budget, allow_zero=True)
        )
        if parsed_max is not None and parsed_max < parsed_min:
            raise InvalidInputError(
                "Max budget tidak boleh lebih kecil dari min budget."
            )
        return parsed_min, parsed_max

    def add_plan(
        self,
        name: str,
        *,
        group: str | int | None = None,
        quantity: int | str = 1,
        min_budget: int | str = 0,
        max_budget: int | str | None = None,
        priority: PlanPriority = "medium",
        category: str | int | None = None,
        account: str | int | None = None,
        target_date: date | str | None = None,
        note: str = "",
        initial_url: str | None = None,
        link_title: str = "",
        listed_price: int | str | None = None,
    ) -> Plan:
        """Create a new future purchase plan and optional initial primary link."""
        cleaned_name = name.strip()
        if not cleaned_name:
            raise InvalidInputError("Nama plan pembelian tidak boleh kosong.")
        if priority not in config.PLAN_PRIORITIES:
            raise InvalidInputError(
                f"Prioritas '{priority}' tidak valid. Pilihan: {', '.join(config.PLAN_PRIORITIES)}"
            )

        parsed_qty = self._parse_plan_quantity(quantity)
        parsed_min, parsed_max = self._parse_budget_range(min_budget, max_budget)

        resolved_group = self.resolve_plan_group(
            group, include_archived=False, allow_none_fallback=True
        )
        category_id = (
            None
            if category is None or not str(category).strip()
            else self.resolve_category(category, "expense", active_only=True).id
        )
        account_id = (
            None
            if account is None or not str(account).strip()
            else self.resolve_account(account, active_only=True).id
        )
        parsed_target = (
            None
            if target_date is None or not str(target_date).strip()
            else parse_date(target_date, self.today())
        )

        created = self.repo.create_plan(
            NewPlan(
                group_id=None if resolved_group is None else resolved_group.id,
                name=cleaned_name,
                quantity=parsed_qty,
                min_budget=parsed_min,
                max_budget=parsed_max,
                priority=priority,
                category_id=category_id,
                account_id=account_id,
                target_date=parsed_target,
                note=note.strip(),
            )
        )

        if initial_url is not None and initial_url.strip():
            self.add_plan_link(
                created.id,
                initial_url,
                title=link_title,
                listed_price=listed_price,
                is_primary=True,
            )
            created = self.repo.get_plan(created.id)
        return created

    def update_plan(
        self,
        identifier: str | int,
        *,
        group: str | int | None = None,
        name: str | None = None,
        quantity: int | str | None = None,
        min_budget: int | str | None = None,
        max_budget: int | str | None = None,
        clear_max_budget: bool = False,
        priority: PlanPriority | None = None,
        category: str | int | None = None,
        clear_category: bool = False,
        account: str | int | None = None,
        clear_account: bool = False,
        target_date: date | str | None = None,
        clear_target_date: bool = False,
        note: str | None = None,
    ) -> Plan:
        """Partially update an existing purchase plan."""
        existing = self.resolve_plan(identifier)

        new_name = existing.name if name is None else name.strip()
        if not new_name:
            raise InvalidInputError("Nama plan pembelian tidak boleh kosong.")

        new_priority = existing.priority if priority is None else priority
        if new_priority not in config.PLAN_PRIORITIES:
            raise InvalidInputError(
                f"Prioritas '{new_priority}' tidak valid. Pilihan: {', '.join(config.PLAN_PRIORITIES)}"
            )

        new_qty = (
            existing.quantity
            if quantity is None
            else self._parse_plan_quantity(quantity)
        )

        raw_min: int | str = existing.min_budget if min_budget is None else min_budget
        if clear_max_budget:
            raw_max: int | str | None = None
        elif max_budget is None:
            raw_max = existing.max_budget
        elif str(max_budget).strip() == "":
            raw_max = None
        else:
            raw_max = max_budget
        new_min, new_max = self._parse_budget_range(raw_min, raw_max)

        if group is None:
            new_group_id = existing.group_id
        elif str(group).strip() == "":
            new_group_id = None
        else:
            resolved_grp = self.resolve_plan_group(
                group, include_archived=True, allow_none_fallback=False
            )
            assert resolved_grp is not None
            new_group_id = resolved_grp.id

        if clear_category:
            new_cat_id = None
        elif category is None:
            new_cat_id = existing.category_id
        elif not str(category).strip():
            new_cat_id = None
        else:
            new_cat_id = self.resolve_category(category, "expense", active_only=True).id

        if clear_account:
            new_acc_id = None
        elif account is None:
            new_acc_id = existing.account_id
        elif not str(account).strip():
            new_acc_id = None
        else:
            new_acc_id = self.resolve_account(account, active_only=True).id

        if clear_target_date:
            new_target_date = None
        elif target_date is None:
            new_target_date = existing.target_date
        elif not str(target_date).strip():
            new_target_date = None
        else:
            new_target_date = parse_date(target_date, self.today())

        new_note = existing.note if note is None else note.strip()

        return self.repo.update_plan(
            existing.id,
            NewPlan(
                group_id=new_group_id,
                name=new_name,
                quantity=new_qty,
                min_budget=new_min,
                max_budget=new_max,
                priority=new_priority,
                category_id=new_cat_id,
                account_id=new_acc_id,
                target_date=new_target_date,
                note=new_note,
                status=existing.status,
                actual_price=existing.actual_price,
                purchased_at=existing.purchased_at,
                transaction_id=existing.transaction_id,
            ),
        )

    def list_plans(
        self,
        *,
        group: str | int | None = None,
        status: PlanStatus | None = None,
        priority: PlanPriority | None = None,
        search: str | None = None,
        include_archived_groups: bool = False,
    ) -> list[Plan]:
        """List purchase plans filtered by group, status, priority, or search text."""
        if status is not None and status not in config.PLAN_STATUSES:
            raise InvalidInputError(
                f"Status '{status}' tidak valid. Pilihan: {', '.join(config.PLAN_STATUSES)}"
            )
        if priority is not None and priority not in config.PLAN_PRIORITIES:
            raise InvalidInputError(
                f"Prioritas '{priority}' tidak valid. Pilihan: {', '.join(config.PLAN_PRIORITIES)}"
            )

        group_id: int | None = None
        if group is not None and str(group).strip():
            resolved = self.resolve_plan_group(
                group, include_archived=True, allow_none_fallback=False
            )
            assert resolved is not None
            group_id = resolved.id

        return self.repo.list_plans(
            PlanFilter(
                group_id=group_id,
                status=status,
                priority=priority,
                search=search.strip() if search else None,
                include_archived_groups=include_archived_groups,
            )
        )

    def get_plan(self, identifier: str | int) -> Plan:
        """Fetch a single purchase plan by ID or fuzzy name."""
        return self.resolve_plan(identifier)

    def mark_plan_bought(
        self,
        identifier: str | int,
        *,
        actual_price: int | str | None = None,
        purchased_at: date | str = "",
        record_expense: bool = False,
        account: str | int | None = None,
        category: str | int | None = None,
        note: str | None = None,
    ) -> Plan:
        """Mark a plan as bought, recording actual purchase price and optional expense transaction."""
        existing = self.resolve_plan(identifier)

        parsed_price: int | None
        if actual_price is not None and str(actual_price).strip():
            parsed_price = parse_amount(actual_price)
        elif record_expense:
            fallback_price = (
                existing.max_budget
                if existing.max_budget and existing.max_budget > 0
                else (existing.min_budget if existing.min_budget > 0 else None)
            )
            if fallback_price is None:
                raise InvalidInputError(
                    "Harga waktu beli wajib diisi untuk mencatat transaksi pengeluaran."
                )
            parsed_price = fallback_price
        else:
            parsed_price = existing.actual_price

        parsed_date = parse_date(purchased_at, self.today())

        new_tx_id = existing.transaction_id
        new_acc_id = existing.account_id
        new_cat_id = existing.category_id

        if record_expense:
            if existing.transaction_id is not None:
                raise InvalidInputError(
                    "Plan ini sudah tercatat sebagai transaksi pengeluaran."
                )
            assert parsed_price is not None
            acc_query: str | int | None = (
                account
                if account is not None and str(account).strip()
                else existing.account_id
            )
            resolved_acc = self.resolve_account(acc_query, active_only=True)

            if category is not None and str(category).strip():
                resolved_cat = self.resolve_category(category, "expense", active_only=True)
            elif existing.category_id is not None:
                resolved_cat = self.resolve_category(
                    existing.category_id, "expense", active_only=True
                )
            else:
                expense_cats = self.repo.list_categories(
                    category_type="expense", active_only=True
                )
                if not expense_cats:
                    raise InvalidInputError("Belum ada kategori pengeluaran aktif.")
                resolved_cat = next(
                    (c for c in expense_cats if c.name.lower() == "lain-lain"),
                    expense_cats[0],
                )

            tx_note = (
                note.strip()
                if note is not None and note.strip()
                else existing.name
            )
            tx = self.record_transaction(
                "expense",
                parsed_price,
                tx_note,
                parsed_date,
                account=resolved_acc.id,
                category=resolved_cat.id,
            )
            new_tx_id = tx.id
            new_acc_id = resolved_acc.id
            new_cat_id = resolved_cat.id
        else:
            if account is not None and str(account).strip():
                new_acc_id = self.resolve_account(account, active_only=True).id
            if category is not None and str(category).strip():
                new_cat_id = self.resolve_category(
                    category, "expense", active_only=True
                ).id

        updated_note = existing.note if note is None else note.strip()
        return self.repo.update_plan(
            existing.id,
            NewPlan(
                group_id=existing.group_id,
                name=existing.name,
                quantity=existing.quantity,
                min_budget=existing.min_budget,
                max_budget=existing.max_budget,
                priority=existing.priority,
                category_id=new_cat_id,
                account_id=new_acc_id,
                target_date=existing.target_date,
                note=updated_note,
                status="bought",
                actual_price=parsed_price,
                purchased_at=parsed_date,
                transaction_id=new_tx_id,
            ),
        )

    def mark_plan_skipped(
        self, identifier: str | int, *, note: str | None = None
    ) -> Plan:
        """Mark a purchase plan as skipped / not bought."""
        existing = self.resolve_plan(identifier)
        updated_note = existing.note if note is None else note.strip()
        return self.repo.update_plan(
            existing.id,
            NewPlan(
                group_id=existing.group_id,
                name=existing.name,
                quantity=existing.quantity,
                min_budget=existing.min_budget,
                max_budget=existing.max_budget,
                priority=existing.priority,
                category_id=existing.category_id,
                account_id=existing.account_id,
                target_date=existing.target_date,
                note=updated_note,
                status="skipped",
                actual_price=None,
                purchased_at=None,
                transaction_id=None,
            ),
        )

    def reopen_plan(self, identifier: str | int) -> Plan:
        """Return a bought or skipped plan back to `planned` status."""
        existing = self.resolve_plan(identifier)
        return self.repo.update_plan(
            existing.id,
            NewPlan(
                group_id=existing.group_id,
                name=existing.name,
                quantity=existing.quantity,
                min_budget=existing.min_budget,
                max_budget=existing.max_budget,
                priority=existing.priority,
                category_id=existing.category_id,
                account_id=existing.account_id,
                target_date=existing.target_date,
                note=existing.note,
                status="planned",
                actual_price=None,
                purchased_at=None,
                transaction_id=None,
            ),
        )

    def delete_plan(self, identifier: str | int) -> Plan:
        """Delete a purchase plan."""
        existing = self.resolve_plan(identifier)
        return self.repo.delete_plan(existing.id)

    def list_plan_links(self, plan_identifier: str | int) -> list[PlanLink]:
        """List all purchase links for a plan."""
        plan = self.resolve_plan(plan_identifier)
        return self.repo.list_plan_links(plan.id)

    def add_plan_link(
        self,
        plan_identifier: str | int,
        url: str,
        *,
        title: str = "",
        listed_price: int | str | None = None,
        is_primary: bool = False,
    ) -> PlanLink:
        """Attach a purchase link to a plan."""
        plan = self.resolve_plan(plan_identifier)
        cleaned_url = url.strip()
        if not cleaned_url:
            raise InvalidInputError("URL pembelian tidak boleh kosong.")
        parsed_price = (
            None
            if listed_price is None or str(listed_price).strip() == ""
            else parse_amount(listed_price)
        )
        existing_links = self.repo.list_plan_links(plan.id)
        make_primary = is_primary or not existing_links
        return self.repo.add_plan_link(
            plan.id,
            cleaned_url,
            title=title,
            listed_price=parsed_price,
            is_primary=make_primary,
        )

    def set_primary_plan_link(self, link_id: int) -> PlanLink:
        """Promote a purchase link to be the primary link for its plan."""
        return self.repo.set_primary_plan_link(link_id)

    def delete_plan_link(self, link_id: int) -> PlanLink:
        """Delete a purchase link by ID."""
        return self.repo.delete_plan_link(link_id)
