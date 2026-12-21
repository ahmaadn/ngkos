"""Application service facade coordinating domain services and repository access."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path

from ngkos_cli.config import (
    AccountType,
    CategoryType,
    PlanPriority,
    PlanStatus,
    TrackPeriod,
    TransactionType,
)
from ngkos_cli.domain.models import (
    Account,
    AccountBalance,
    BudgetStatus,
    Category,
    MonthlySummary,
    Plan,
    PlanGroup,
    PlanGroupSummary,
    PlanLink,
    RecurringBill,
    RecurringBillStatus,
    Track,
    TrackCardSummary,
    TrackDetail,
    Transaction,
)
from ngkos_cli.services.accounts import AccountService
from ngkos_cli.services.backup import BackupService
from ngkos_cli.services.budgets import BudgetService
from ngkos_cli.services.ledger import LedgerService
from ngkos_cli.services.plans import PlanService
from ngkos_cli.services.resolvers import EntityResolver
from ngkos_cli.services.tracks import TrackService
from ngkos_cli.storage.base import TransactionRepository
from ngkos_cli.storage.sqlite.connection import resolve_db_path as _resolve_sqlite_db_path
from ngkos_cli.storage.sqlite.repository import SqliteRepository

__all__ = ("ServiceNgkos",)


class ServiceNgkos:
    """High-level application facade over domain services and `TransactionRepository`."""

    def __init__(
        self,
        repo: TransactionRepository,
        time: Callable[[], date] = date.today,
    ) -> None:
        self.repo = repo
        self.time = time
        self.resolver = EntityResolver(repo)
        self.accounts = AccountService(repo, self.resolver)
        self.budgets = BudgetService(repo, self.resolver, self.today)
        self.ledger = LedgerService(repo, self.resolver, self.today)
        self.plans = PlanService(repo, self.resolver, self.ledger, self.today)
        self.tracks = TrackService(repo, self.resolver, self.today)
        self.backups = BackupService(repo)

    @staticmethod
    def resolve_db_path(db_path: Path | str | None = None) -> Path:
        """Resolve the database file path without opening a connection."""
        return _resolve_sqlite_db_path(db_path)

    @classmethod
    def new(
        cls,
        db_path: Path | str | None = None,
        time: Callable[[], date] = date.today,
        *,
        auto_backup: bool = True,
    ) -> ServiceNgkos:
        """Create a service instance backed by a resolved SQLite repository."""
        service = cls(SqliteRepository(db_path), time=time)
        if auto_backup:
            service.backups.run_auto_backup_if_due()
        return service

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
        return self.resolver.resolve_account(query, active_only=active_only, allow_id=allow_id)

    def resolve_category(
        self,
        query: str | int,
        category_type: CategoryType,
        *,
        active_only: bool = True,
        allow_id: bool = True,
    ) -> Category:
        """Resolve a category within `category_type` by ID or fuzzy name."""
        return self.resolver.resolve_category(
            query, category_type, active_only=active_only, allow_id=allow_id
        )

    def resolve_category_ids_for_filter(
        self,
        query: str,
        category_type: CategoryType | None = None,
    ) -> tuple[int, ...]:
        """Resolve matching category IDs across active and inactive categories for filters."""
        return self.resolver.resolve_category_ids_for_filter(query, category_type=category_type)

    def resolve_bill(self, query: str | int, *, active_only: bool = False) -> RecurringBill:
        """Resolve a recurring bill by ID or fuzzy name."""
        return self.resolver.resolve_bill(query, active_only=active_only)

    def resolve_plan_group(
        self,
        query: str | int | None,
        *,
        include_archived: bool = False,
        allow_none_fallback: bool = True,
    ) -> PlanGroup | None:
        """Resolve a plan group by ID or fuzzy name, defaulting to `Umum` when None."""
        return self.resolver.resolve_plan_group(
            query,
            include_archived=include_archived,
            allow_none_fallback=allow_none_fallback,
        )

    def resolve_plan(self, query: str | int) -> Plan:
        """Resolve a purchase plan by ID or fuzzy name."""
        return self.resolver.resolve_plan(query)

    # ------------------------------------------------------------------
    # Transactions & Monthly Summary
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
        parent_transaction_id: int | None = None,
        raise_parent: bool = False,
    ) -> Transaction:
        """Validate and persist a new income, expense, transfer, or detail transaction."""
        return self.ledger.record_transaction(
            tx_type,
            amount,
            note,
            transaction_date,
            account=account,
            to_account=to_account,
            category=category,
            recurring_bill_id=recurring_bill_id,
            parent_transaction_id=parent_transaction_id,
            raise_parent=raise_parent,
        )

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
        """Partially update an existing transaction while enforcing schema invariants."""
        return self.ledger.update_transaction(
            transaction_id,
            amount=amount,
            note=note,
            transaction_date=transaction_date,
            category=category,
            account=account,
            to_account=to_account,
            raise_parent=raise_parent,
        )

    def delete_transaction(self, transaction_id: int) -> Transaction:
        """Delete a transaction by ID and return the deleted record."""
        return self.ledger.delete_transaction(transaction_id)

    def get_transaction(self, transaction_id: int) -> Transaction:
        """Fetch a single transaction by ID."""
        return self.ledger.get_transaction(transaction_id)

    def list_transaction_children(self, parent_id: int) -> list[Transaction]:
        """Return child detail transactions belonging to a top-level expense."""
        return self.ledger.list_transaction_children(parent_id)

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
        return self.ledger.list_transactions(
            limit=limit,
            date_from=date_from,
            date_to=date_to,
            search=search,
            category=category,
            account=account,
            transaction_type=transaction_type,
            include_children=include_children,
            parent_transaction_id=parent_transaction_id,
        )

    def list_month_transactions(self, month: date | str | None = None) -> list[Transaction]:
        """List all transactions for the specified month (defaults to current month)."""
        return self.ledger.list_month_transactions(month)

    def get_monthly_summary(self, month: date | str | None = None) -> MonthlySummary:
        """Compute complete cashflow, category, balance, and budget summary for a month."""
        return self.ledger.get_monthly_summary(month)

    # ------------------------------------------------------------------
    # Balances, Accounts & Categories
    # ------------------------------------------------------------------

    def get_account_balances(self, *, include_inactive: bool = False) -> list[AccountBalance]:
        """Return account balances (active accounts by default)."""
        return self.accounts.get_account_balances(include_inactive=include_inactive)

    def get_total_balance(self) -> int:
        """Sum current balances across all active accounts."""
        return self.accounts.get_total_balance()

    def add_account(
        self,
        name: str,
        account_type: AccountType,
        initial_balance: int | str = 0,
    ) -> Account:
        """Create a new account."""
        return self.accounts.add_account(name, account_type, initial_balance)

    def list_accounts(self, *, include_inactive: bool = False) -> list[AccountBalance]:
        """List accounts with current balances."""
        return self.accounts.list_accounts(include_inactive=include_inactive)

    def toggle_account(self, identifier: str | int) -> Account:
        """Toggle active status of an account."""
        return self.accounts.toggle_account(identifier)

    def add_category(self, name: str, category_type: CategoryType) -> Category:
        """Create a new income or expense category."""
        return self.accounts.add_category(name, category_type)

    def list_categories(
        self,
        category_type: CategoryType | None = None,
        *,
        include_inactive: bool = False,
    ) -> list[Category]:
        """List categories optionally filtered by type and active flag."""
        return self.accounts.list_categories(
            category_type=category_type, include_inactive=include_inactive
        )

    def toggle_category(
        self,
        identifier: str | int,
        category_type: CategoryType | None = None,
    ) -> Category:
        """Toggle active status of a category."""
        return self.accounts.toggle_category(identifier, category_type=category_type)

    # ------------------------------------------------------------------
    # Budgets & Recurring Bills
    # ------------------------------------------------------------------

    def get_budget_alert(
        self, category_id: int | None, transaction_date: date
    ) -> BudgetStatus | None:
        """Return budget status if an expense category has a budget for that month."""
        return self.budgets.get_budget_alert(category_id, transaction_date)

    def set_budget(
        self,
        category: str | int,
        limit_amount: int | str,
        month: date | str | None = None,
    ) -> BudgetStatus:
        """Set or update a monthly budget for an expense category."""
        return self.budgets.set_budget(category, limit_amount, month)

    def list_budget_statuses(self, month: date | str | None = None) -> list[BudgetStatus]:
        """List budget usage statuses for a month (defaults to current month)."""
        return self.budgets.list_budget_statuses(month)

    def remove_budget(
        self,
        category: str | int,
        month: date | str | None = None,
    ) -> Category:
        """Remove a monthly budget for an expense category and return the category."""
        return self.budgets.remove_budget(category, month)

    def add_recurring_bill(
        self,
        name: str,
        amount: int | str,
        category: str | int,
        due_day: int | str,
        default_account: str | int | None = None,
    ) -> RecurringBill:
        """Create a new monthly recurring bill template."""
        return self.budgets.add_recurring_bill(name, amount, category, due_day, default_account)

    def list_recurring_bills(
        self,
        month: date | str | None = None,
        *,
        include_inactive: bool = False,
    ) -> list[RecurringBillStatus]:
        """List recurring bills with payment status for the specified month."""
        return self.budgets.list_recurring_bills(month, include_inactive=include_inactive)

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
        return self.budgets.pay_recurring_bill(
            identifier,
            note,
            transaction_date,
            account=account,
            amount=amount,
        )

    def toggle_recurring_bill(self, identifier: str | int) -> RecurringBill:
        """Toggle active status of a recurring bill."""
        return self.budgets.toggle_recurring_bill(identifier)

    # ------------------------------------------------------------------
    # Future Purchase Plans (Groups, Plans, Purchase Links)
    # ------------------------------------------------------------------

    def list_plan_groups(self, *, include_archived: bool = False) -> list[PlanGroup]:
        """List plan groups."""
        return self.plans.list_plan_groups(include_archived=include_archived)

    def list_plan_group_summaries(
        self, *, include_archived: bool = False
    ) -> list[PlanGroupSummary]:
        """List plan groups with item counts and budget summary totals."""
        return self.plans.list_plan_group_summaries(include_archived=include_archived)

    def add_plan_group(
        self,
        name: str,
        *,
        description: str = "",
        target_month: date | str | None = None,
        sort_order: int | str = 0,
    ) -> PlanGroup:
        """Create a new purchase plan group."""
        return self.plans.add_plan_group(
            name,
            description=description,
            target_month=target_month,
            sort_order=sort_order,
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
        return self.plans.update_plan_group(
            identifier,
            name=name,
            description=description,
            target_month=target_month,
            clear_target_month=clear_target_month,
            sort_order=sort_order,
        )

    def toggle_plan_group_archive(self, identifier: str | int) -> PlanGroup:
        """Archive or unarchive a plan group."""
        return self.plans.toggle_plan_group_archive(identifier)

    def delete_plan_group(self, identifier: str | int) -> PlanGroup:
        """Delete a plan group."""
        return self.plans.delete_plan_group(identifier)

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
        return self.plans.add_plan(
            name,
            group=group,
            quantity=quantity,
            min_budget=min_budget,
            max_budget=max_budget,
            priority=priority,
            category=category,
            account=account,
            target_date=target_date,
            note=note,
            initial_url=initial_url,
            link_title=link_title,
            listed_price=listed_price,
        )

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
        return self.plans.update_plan(
            identifier,
            group=group,
            name=name,
            quantity=quantity,
            min_budget=min_budget,
            max_budget=max_budget,
            clear_max_budget=clear_max_budget,
            priority=priority,
            category=category,
            clear_category=clear_category,
            account=account,
            clear_account=clear_account,
            target_date=target_date,
            clear_target_date=clear_target_date,
            note=note,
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
        return self.plans.list_plans(
            group=group,
            status=status,
            priority=priority,
            search=search,
            include_archived_groups=include_archived_groups,
        )

    def get_plan(self, identifier: str | int) -> Plan:
        """Fetch a single purchase plan by ID or fuzzy name."""
        return self.plans.get_plan(identifier)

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
        """Mark a plan as bought, recording actual price and optional expense transaction."""
        return self.plans.mark_plan_bought(
            identifier,
            actual_price=actual_price,
            purchased_at=purchased_at,
            record_expense=record_expense,
            account=account,
            category=category,
            note=note,
        )

    def mark_plan_skipped(self, identifier: str | int, *, note: str | None = None) -> Plan:
        """Mark a purchase plan as skipped / not bought."""
        return self.plans.mark_plan_skipped(identifier, note=note)

    def reopen_plan(self, identifier: str | int) -> Plan:
        """Return a bought or skipped plan back to `planned` status."""
        return self.plans.reopen_plan(identifier)

    def delete_plan(self, identifier: str | int) -> Plan:
        """Delete a purchase plan."""
        return self.plans.delete_plan(identifier)

    def list_plan_links(self, plan_identifier: str | int) -> list[PlanLink]:
        """List all purchase links for a plan."""
        return self.plans.list_plan_links(plan_identifier)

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
        return self.plans.add_plan_link(
            plan_identifier,
            url,
            title=title,
            listed_price=listed_price,
            is_primary=is_primary,
        )

    def set_primary_plan_link(self, link_id: int) -> PlanLink:
        """Promote a purchase link to be the primary link for its plan."""
        return self.plans.set_primary_plan_link(link_id)

    def delete_plan_link(self, link_id: int) -> PlanLink:
        """Delete a purchase link by ID."""
        return self.plans.delete_plan_link(link_id)

    # ------------------------------------------------------------------
    # Transaction Tracks
    # ------------------------------------------------------------------

    def resolve_track(self, query: str | int) -> Track:
        """Resolve a transaction track by ID or fuzzy name."""
        return self.resolver.resolve_track(query)

    def list_tracks(self) -> list[Track]:
        """List all transaction tracks."""
        return self.tracks.list_tracks()

    def get_track(self, identifier: str | int) -> Track:
        """Fetch a transaction track by ID or fuzzy name."""
        return self.tracks.get_track(identifier)

    def create_track(
        self,
        name: str,
        *,
        description: str = "",
        sort_order: int | str = 0,
        categories: Sequence[str | int] = (),
    ) -> Track:
        """Create a new transaction track grouping existing categories."""
        return self.tracks.create_track(
            name,
            description=description,
            sort_order=sort_order,
            categories=categories,
        )

    def update_track(
        self,
        identifier: str | int,
        *,
        name: str | None = None,
        description: str | None = None,
        sort_order: int | str | None = None,
        categories: Sequence[str | int] | None = None,
    ) -> Track:
        """Update an existing transaction track."""
        return self.tracks.update_track(
            identifier,
            name=name,
            description=description,
            sort_order=sort_order,
            categories=categories,
        )

    def delete_track(self, identifier: str | int) -> Track:
        """Delete a transaction track without affecting transactions or categories."""
        return self.tracks.delete_track(identifier)

    def list_track_summaries(
        self,
        *,
        period: TrackPeriod = "month",
        reference_month: date | str | None = None,
    ) -> list[TrackCardSummary]:
        """Compute card summaries for all tracks in the chosen period."""
        return self.tracks.list_track_summaries(period=period, reference_month=reference_month)

    def get_track_detail(
        self,
        identifier: str | int,
        *,
        period: TrackPeriod = "month",
        reference_month: date | str | None = None,
        category_id: int | None = None,
        search: str | None = None,
    ) -> TrackDetail:
        """Return detailed analytics, trend buckets, and transactions for a track."""
        return self.tracks.get_track_detail(
            identifier,
            period=period,
            reference_month=reference_month,
            category_id=category_id,
            search=search,
        )
