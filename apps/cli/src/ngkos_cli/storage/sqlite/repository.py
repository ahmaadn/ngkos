"""SQLite repository facade composing domain stores and connection management."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import date
from pathlib import Path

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
    Track,
    Transaction,
    TransactionFilter,
)
from ngkos_cli.storage.sqlite.accounts import SqliteAccountStore
from ngkos_cli.storage.sqlite.budgets import SqliteBudgetStore
from ngkos_cli.storage.sqlite.connection import SqliteConnectionManager, resolve_db_path
from ngkos_cli.storage.sqlite.plans import SqlitePlanStore
from ngkos_cli.storage.sqlite.tracks import SqliteTrackStore
from ngkos_cli.storage.sqlite.transactions import SqliteTransactionStore

__all__ = (
    "SqliteRepository",
    "resolve_db_path",
)


class SqliteRepository:
    """SQLite persistence facade delegating to focused domain stores."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self._db = SqliteConnectionManager(db_path)
        self._accounts = SqliteAccountStore(self._db)
        self._transactions = SqliteTransactionStore(self._db)
        self._budgets = SqliteBudgetStore(self._db)
        self._plans = SqlitePlanStore(self._db)
        self._tracks = SqliteTrackStore(self._db)

    @property
    def db_path(self) -> Path:
        """Return the resolved path for the database."""
        return self._db.db_path

    def close(self) -> None:
        """Close persistent in-memory database connection if present."""
        self._db.close()

    def reset_all_data(self) -> None:
        """Delete all records across all tables without re-seeding."""
        self._db.reset_all_data()

    def backup_to(self, target_path: Path) -> Path:
        """Write a WAL-safe backup copy of the database to ``target_path``."""
        return self._db.backup_to(target_path)

    def restore_from(self, source_path: Path) -> None:
        """Validate and restore database contents from ``source_path``."""
        self._db.restore_from(source_path)

    def has_user_data(self) -> bool:
        """Return whether the database contains any user-created records."""
        return self._db.has_user_data()

    @contextmanager
    def connection(self, foreign_keys: bool = True) -> Iterator[sqlite3.Connection]:
        """Provide a transactional SQLite connection."""
        with self._db.connection(foreign_keys=foreign_keys) as conn:
            yield conn

    def initialize(self) -> None:
        """Run automatic schema migrations and legacy upgrades up to DB_SCHEMA_VERSION."""
        self._db.initialize()

    # ------------------------------------------------------------------
    # Accounts
    # ------------------------------------------------------------------

    def list_accounts(self, active_only: bool = True) -> list[Account]:
        """List financial accounts ordered by active status and ID."""
        return self._accounts.list_accounts(active_only=active_only)

    def list_account_balances(self, active_only: bool = True) -> list[AccountBalance]:
        """Return accounts along with their computed current balances."""
        return self._accounts.list_account_balances(active_only=active_only)

    def get_account(self, account_id: int) -> Account:
        """Fetch an account by ID."""
        return self._accounts.get_account(account_id)

    def create_account(
        self,
        name: str,
        account_type: AccountType,
        initial_balance: int = 0,
    ) -> Account:
        """Create a new financial account."""
        return self._accounts.create_account(name, account_type, initial_balance)

    def toggle_account(self, account_id: int) -> Account:
        """Toggle the `is_active` flag of an account."""
        return self._accounts.toggle_account(account_id)

    # ------------------------------------------------------------------
    # Categories
    # ------------------------------------------------------------------

    def list_categories(
        self,
        category_type: CategoryType | None = None,
        active_only: bool = True,
    ) -> list[Category]:
        """List categories optionally filtered by type and active status."""
        return self._accounts.list_categories(category_type=category_type, active_only=active_only)

    def get_category(self, category_id: int) -> Category:
        """Fetch a category by ID."""
        return self._accounts.get_category(category_id)

    def create_category(self, name: str, category_type: CategoryType) -> Category:
        """Create a new category."""
        return self._accounts.create_category(name, category_type)

    def toggle_category(self, category_id: int) -> Category:
        """Toggle the `is_active` flag of a category."""
        return self._accounts.toggle_category(category_id)

    # ------------------------------------------------------------------
    # Transactions
    # ------------------------------------------------------------------

    def create_transaction(self, data: NewTransaction) -> Transaction:
        """Insert a new transaction record."""
        return self._transactions.create_transaction(data)

    def create_detail_and_raise_parent(
        self, data: NewTransaction, new_parent_amount: int
    ) -> Transaction:
        """Atomically raise parent expense amount and insert a new detail row."""
        return self._transactions.create_detail_and_raise_parent(data, new_parent_amount)

    def update_transaction(self, transaction_id: int, data: NewTransaction) -> Transaction:
        """Update an existing transaction record."""
        return self._transactions.update_transaction(transaction_id, data)

    def update_detail_and_raise_parent(
        self,
        transaction_id: int,
        data: NewTransaction,
        parent_id: int,
        new_parent_amount: int,
    ) -> Transaction:
        """Atomically raise parent expense amount and update a child detail row."""
        return self._transactions.update_detail_and_raise_parent(
            transaction_id, data, parent_id, new_parent_amount
        )

    def update_parent_with_sync(self, transaction_id: int, data: NewTransaction) -> Transaction:
        """Atomically update a parent transaction and sync account/date to all children."""
        return self._transactions.update_parent_with_sync(transaction_id, data)

    def delete_transaction(self, transaction_id: int) -> Transaction:
        """Delete a transaction and return the deleted record."""
        return self._transactions.delete_transaction(transaction_id)

    def get_transaction(self, transaction_id: int) -> Transaction:
        """Fetch a single transaction with joined metadata."""
        return self._transactions.get_transaction(transaction_id)

    def list_transactions(self, filters: TransactionFilter | None = None) -> list[Transaction]:
        """Query transactions with optional filters, ordered newest first."""
        return self._transactions.list_transactions(filters=filters)

    def list_transaction_children(self, parent_id: int) -> list[Transaction]:
        """List all child detail transactions belonging to `parent_id`, ordered oldest first."""
        return self._transactions.list_transaction_children(parent_id)

    def list_transactions_by_month(self, month: date) -> list[Transaction]:
        """List all top-level transactions within the given calendar month, newest first."""
        return self._transactions.list_transactions_by_month(month)

    def list_effective_transactions(
        self, filters: TransactionFilter | None = None
    ) -> list[Transaction]:
        """Query effective category-level rows (children + positive parent remainders)."""
        return self._transactions.list_effective_transactions(filters=filters)

    def list_effective_transactions_by_month(self, month: date) -> list[Transaction]:
        """List all effective transactions within the given calendar month, newest first."""
        return self._transactions.list_effective_transactions_by_month(month)

    def balance_before(self, target_date: date) -> int:
        """Compute cumulative balance across all accounts before `target_date`."""
        return self._transactions.balance_before(target_date)

    # ------------------------------------------------------------------
    # Budgets
    # ------------------------------------------------------------------

    def upsert_budget(self, category_id: int, month: str, limit_amount: int) -> BudgetStatus:
        """Create or update a monthly budget limit for a category."""
        return self._budgets.upsert_budget(category_id, month, limit_amount)

    def delete_budget(self, category_id: int, month: str) -> None:
        """Delete a monthly budget entry."""
        self._budgets.delete_budget(category_id, month)

    def list_budget_status(self, month: str) -> list[BudgetStatus]:
        """List all budget statuses for `month` (`YYYY-MM`)."""
        return self._budgets.list_budget_status(month)

    def get_budget_status(self, category_id: int, month: str) -> BudgetStatus | None:
        """Return budget status for a single category and month, if configured."""
        return self._budgets.get_budget_status(category_id, month)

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
        return self._budgets.create_recurring_bill(
            name, amount, category_id, due_day, default_account_id
        )

    def list_recurring_bills(self, active_only: bool = True) -> list[RecurringBill]:
        """List recurring bills ordered by due day and name."""
        return self._budgets.list_recurring_bills(active_only=active_only)

    def get_recurring_bill(self, bill_id: int) -> RecurringBill:
        """Fetch a recurring bill by ID."""
        return self._budgets.get_recurring_bill(bill_id)

    def toggle_recurring_bill(self, bill_id: int) -> RecurringBill:
        """Toggle the `is_active` flag of a recurring bill."""
        return self._budgets.toggle_recurring_bill(bill_id)

    def list_bill_payments_for_month(self, month: date | str) -> dict[int, tuple[int, int, date]]:
        """Map `recurring_bill_id` to `(transaction_id, total_paid, latest_date)` in a month."""
        return self._budgets.list_bill_payments_for_month(month)

    # ------------------------------------------------------------------
    # Plan Groups, Plans & Purchase Links
    # ------------------------------------------------------------------

    def list_plan_groups(self, include_archived: bool = False) -> list[PlanGroup]:
        """List purchase plan groups ordered by archive state, sort order, and name."""
        return self._plans.list_plan_groups(include_archived=include_archived)

    def list_plan_group_summaries(self, include_archived: bool = False) -> list[PlanGroupSummary]:
        """List plan groups with aggregated item counts and budget totals."""
        return self._plans.list_plan_group_summaries(include_archived=include_archived)

    def get_plan_group(self, group_id: int) -> PlanGroup:
        """Fetch a plan group by ID."""
        return self._plans.get_plan_group(group_id)

    def create_plan_group(
        self,
        name: str,
        *,
        description: str = "",
        target_month: str | None = None,
        sort_order: int = 0,
    ) -> PlanGroup:
        """Create a new plan group."""
        return self._plans.create_plan_group(
            name,
            description=description,
            target_month=target_month,
            sort_order=sort_order,
        )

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
        return self._plans.update_plan_group(
            group_id,
            name=name,
            description=description,
            target_month=target_month,
            sort_order=sort_order,
        )

    def toggle_plan_group_archive(self, group_id: int) -> PlanGroup:
        """Toggle `is_archived` flag on a plan group."""
        return self._plans.toggle_plan_group_archive(group_id)

    def delete_plan_group(self, group_id: int) -> PlanGroup:
        """Delete a plan group (plans inside remain ungrouped with NULL `group_id`)."""
        return self._plans.delete_plan_group(group_id)

    def list_plans(self, filters: PlanFilter | None = None) -> list[Plan]:
        """List purchase plans filtered by group, status, priority, or search text."""
        return self._plans.list_plans(filters=filters)

    def get_plan(self, plan_id: int) -> Plan:
        """Fetch a single purchase plan detail row by ID."""
        return self._plans.get_plan(plan_id)

    def create_plan(self, data: NewPlan) -> Plan:
        """Create a new purchase plan."""
        return self._plans.create_plan(data)

    def update_plan(self, plan_id: int, data: NewPlan) -> Plan:
        """Update an existing purchase plan."""
        return self._plans.update_plan(plan_id, data)

    def delete_plan(self, plan_id: int) -> Plan:
        """Delete a purchase plan and its cascade-linked URLs."""
        return self._plans.delete_plan(plan_id)

    def list_plan_links(self, plan_id: int) -> list[PlanLink]:
        """List purchase links attached to a plan, primary first."""
        return self._plans.list_plan_links(plan_id)

    def get_plan_link(self, link_id: int) -> PlanLink:
        """Fetch a single purchase link by ID."""
        return self._plans.get_plan_link(link_id)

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
        return self._plans.add_plan_link(
            plan_id,
            url,
            title=title,
            listed_price=listed_price,
            is_primary=is_primary,
        )

    def set_primary_plan_link(self, link_id: int) -> PlanLink:
        """Mark a purchase link as the primary link for its plan."""
        return self._plans.set_primary_plan_link(link_id)

    def delete_plan_link(self, link_id: int) -> PlanLink:
        """Delete a purchase link by ID."""
        return self._plans.delete_plan_link(link_id)

    # ------------------------------------------------------------------
    # Transaction Tracks
    # ------------------------------------------------------------------

    def list_tracks(self) -> list[Track]:
        """List all tracks ordered by sort order and name."""
        return self._tracks.list_tracks()

    def get_track(self, track_id: int) -> Track:
        """Fetch a single track by ID."""
        return self._tracks.get_track(track_id)

    def create_track(
        self,
        name: str,
        *,
        description: str = "",
        sort_order: int = 0,
        category_ids: Sequence[int] = (),
    ) -> Track:
        """Create a new transaction track with linked categories."""
        return self._tracks.create_track(
            name,
            description=description,
            sort_order=sort_order,
            category_ids=category_ids,
        )

    def update_track(
        self,
        track_id: int,
        *,
        name: str,
        description: str,
        sort_order: int,
        category_ids: Sequence[int],
    ) -> Track:
        """Update track metadata and replace its linked categories."""
        return self._tracks.update_track(
            track_id,
            name=name,
            description=description,
            sort_order=sort_order,
            category_ids=category_ids,
        )

    def delete_track(self, track_id: int) -> Track:
        """Delete a track without modifying any transactions or categories."""
        return self._tracks.delete_track(track_id)

    def list_track_categories(self, track_id: int | None = None) -> dict[int, list[Category]]:
        """Map track IDs to their linked `Category` objects (including inactive ones)."""
        return self._tracks.list_track_categories(track_id=track_id)
