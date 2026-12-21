"""Storage repository protocol definitions."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Protocol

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


class TransactionRepository(Protocol):
    """Persistence protocol required by application services."""

    @property
    def db_path(self) -> Path:
        """Return the resolved path for the backing store."""
        ...

    def close(self) -> None:
        """Release any open storage connections."""
        ...

    def reset_all_data(self) -> None:
        """Delete all records across all tables without re-seeding."""
        ...

    def backup_to(self, target_path: Path) -> Path:
        """Write a consistent backup copy of the database to ``target_path``."""
        ...

    def restore_from(self, source_path: Path) -> None:
        """Validate and restore database contents from ``source_path``."""
        ...

    def has_user_data(self) -> bool:
        """Return whether the database contains any user-created records."""
        ...

    # Accounts
    def list_accounts(self, active_only: bool = True) -> list[Account]: ...

    def list_account_balances(self, active_only: bool = True) -> list[AccountBalance]: ...

    def get_account(self, account_id: int) -> Account: ...

    def create_account(
        self,
        name: str,
        account_type: AccountType,
        initial_balance: int = 0,
    ) -> Account: ...

    def toggle_account(self, account_id: int) -> Account: ...

    # Categories
    def list_categories(
        self,
        category_type: CategoryType | None = None,
        active_only: bool = True,
    ) -> list[Category]: ...

    def get_category(self, category_id: int) -> Category: ...

    def create_category(self, name: str, category_type: CategoryType) -> Category: ...

    def toggle_category(self, category_id: int) -> Category: ...

    # Transactions
    def create_transaction(self, data: NewTransaction) -> Transaction: ...

    def create_detail_and_raise_parent(
        self, data: NewTransaction, new_parent_amount: int
    ) -> Transaction: ...

    def update_transaction(self, transaction_id: int, data: NewTransaction) -> Transaction: ...

    def update_detail_and_raise_parent(
        self,
        transaction_id: int,
        data: NewTransaction,
        parent_id: int,
        new_parent_amount: int,
    ) -> Transaction: ...

    def update_parent_with_sync(self, transaction_id: int, data: NewTransaction) -> Transaction: ...

    def delete_transaction(self, transaction_id: int) -> Transaction: ...

    def get_transaction(self, transaction_id: int) -> Transaction: ...

    def list_transactions(self, filters: TransactionFilter | None = None) -> list[Transaction]: ...

    def list_transaction_children(self, parent_id: int) -> list[Transaction]: ...

    def list_transactions_by_month(self, month: date) -> list[Transaction]: ...

    def list_effective_transactions(
        self, filters: TransactionFilter | None = None
    ) -> list[Transaction]: ...

    def list_effective_transactions_by_month(self, month: date) -> list[Transaction]: ...

    def balance_before(self, target_date: date) -> int: ...

    # Budgets
    def upsert_budget(self, category_id: int, month: str, limit_amount: int) -> BudgetStatus: ...

    def delete_budget(self, category_id: int, month: str) -> None: ...

    def list_budget_status(self, month: str) -> list[BudgetStatus]: ...

    def get_budget_status(self, category_id: int, month: str) -> BudgetStatus | None: ...

    # Recurring Bills
    def create_recurring_bill(
        self,
        name: str,
        amount: int,
        category_id: int,
        due_day: int,
        default_account_id: int | None = None,
    ) -> RecurringBill: ...

    def list_recurring_bills(self, active_only: bool = True) -> list[RecurringBill]: ...

    def get_recurring_bill(self, bill_id: int) -> RecurringBill: ...

    def toggle_recurring_bill(self, bill_id: int) -> RecurringBill: ...

    def list_bill_payments_for_month(
        self, month: date | str
    ) -> dict[int, tuple[int, int, date]]: ...

    # Plan Groups, Plans & Purchase Links
    def list_plan_groups(self, include_archived: bool = False) -> list[PlanGroup]: ...

    def list_plan_group_summaries(
        self, include_archived: bool = False
    ) -> list[PlanGroupSummary]: ...

    def get_plan_group(self, group_id: int) -> PlanGroup: ...

    def create_plan_group(
        self,
        name: str,
        *,
        description: str = "",
        target_month: str | None = None,
        sort_order: int = 0,
    ) -> PlanGroup: ...

    def update_plan_group(
        self,
        group_id: int,
        *,
        name: str,
        description: str,
        target_month: str | None,
        sort_order: int,
    ) -> PlanGroup: ...

    def toggle_plan_group_archive(self, group_id: int) -> PlanGroup: ...

    def delete_plan_group(self, group_id: int) -> PlanGroup: ...

    def list_plans(self, filters: PlanFilter | None = None) -> list[Plan]: ...

    def get_plan(self, plan_id: int) -> Plan: ...

    def create_plan(self, data: NewPlan) -> Plan: ...

    def update_plan(self, plan_id: int, data: NewPlan) -> Plan: ...

    def delete_plan(self, plan_id: int) -> Plan: ...

    def list_plan_links(self, plan_id: int) -> list[PlanLink]: ...

    def get_plan_link(self, link_id: int) -> PlanLink: ...

    def add_plan_link(
        self,
        plan_id: int,
        url: str,
        *,
        title: str = "",
        listed_price: int | None = None,
        is_primary: bool = False,
    ) -> PlanLink: ...

    def set_primary_plan_link(self, link_id: int) -> PlanLink: ...

    def delete_plan_link(self, link_id: int) -> PlanLink: ...

    # Transaction Tracks
    def list_tracks(self) -> list[Track]: ...

    def get_track(self, track_id: int) -> Track: ...

    def create_track(
        self,
        name: str,
        *,
        description: str = "",
        sort_order: int = 0,
        category_ids: Sequence[int] = (),
    ) -> Track: ...

    def update_track(
        self,
        track_id: int,
        *,
        name: str,
        description: str,
        sort_order: int,
        category_ids: Sequence[int],
    ) -> Track: ...

    def delete_track(self, track_id: int) -> Track: ...

    def list_track_categories(self, track_id: int | None = None) -> dict[int, list[Category]]: ...
