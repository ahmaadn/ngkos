"""Domain dataclasses for ngkos transactions, accounts, budgets, bills, and plans."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Literal

type TransactionType = Literal["income", "expense", "transfer"]
type CategoryType = Literal["income", "expense"]
type AccountType = Literal["cash", "bank", "ewallet"]
type PlanStatus = Literal["planned", "bought", "skipped"]
type PlanPriority = Literal["low", "medium", "high"]
type TrackPeriod = Literal["12h", "24h", "7d", "30d", "month", "3m", "year", "all"]
type TrackCategoryMode = Literal["expense", "income", "mixed", "empty"]
type BackupKind = Literal["auto", "manual", "migration"]


@dataclass(frozen=True, slots=True)
class Account:
    """Financial account entity (cash, bank, or e-wallet)."""

    id: int
    name: str
    type: AccountType
    initial_balance: int
    is_active: bool
    created_at: str


@dataclass(frozen=True, slots=True)
class AccountBalance:
    """Account with its computed current balance."""

    id: int
    name: str
    type: AccountType
    initial_balance: int
    current_balance: int
    is_active: bool = True


@dataclass(frozen=True, slots=True)
class Category:
    """Income or expense category."""

    id: int
    name: str
    type: CategoryType
    is_active: bool


@dataclass(frozen=True, slots=True)
class RecurringBill:
    """Monthly recurring bill template."""

    id: int
    name: str
    amount: int
    category_id: int
    category_name: str
    default_account_id: int | None
    default_account_name: str | None
    due_day: int
    is_active: bool


@dataclass(frozen=True, slots=True)
class RecurringBillStatus:
    """Monthly payment status for a recurring bill."""

    bill: RecurringBill
    month: str
    is_paid: bool
    paid_amount: int = 0
    paid_date: date | None = None
    transaction_id: int | None = None


@dataclass(frozen=True, slots=True)
class NewTransaction:
    """Validated payload for creating or updating a transaction."""

    type: TransactionType
    amount: int
    account_id: int
    note: str
    transaction_date: date
    to_account_id: int | None = None
    category_id: int | None = None
    recurring_bill_id: int | None = None
    parent_transaction_id: int | None = None


@dataclass(frozen=True, slots=True)
class Transaction:
    """Persisted transaction with joined account, category, and bill labels."""

    id: int
    type: TransactionType
    amount: int
    account_id: int
    account_name: str
    to_account_id: int | None
    to_account_name: str | None
    category_id: int | None
    category_name: str | None
    recurring_bill_id: int | None
    recurring_bill_name: str | None
    note: str
    transaction_date: date
    created_at: str
    updated_at: str
    parent_transaction_id: int | None = None
    detail_count: int = 0
    allocated_amount: int = 0
    matched_child_note: str | None = None
    is_remainder: bool = False

    @property
    def signed_amount(self) -> int:
        """Signed cashflow impact (positive for income, negative for expense, 0 for transfer)."""
        if self.type == "income":
            return self.amount
        if self.type == "expense":
            return -self.amount
        return 0

    @property
    def is_child(self) -> bool:
        """Return True when this transaction is a detail row linked to a parent expense."""
        return self.parent_transaction_id is not None

    @property
    def has_details(self) -> bool:
        """Return True when this parent transaction has at least one child detail row."""
        return self.detail_count > 0

    @property
    def unallocated_amount(self) -> int:
        """Remaining parent amount not yet allocated to detail rows."""
        if self.parent_transaction_id is not None:
            return 0
        return max(0, self.amount - self.allocated_amount)


@dataclass(frozen=True, slots=True)
class TransactionFilter:
    """Query criteria for filtering transaction logs and exports."""

    limit: int | None = None
    date_from: date | None = None
    date_to: date | None = None
    search: str | None = None
    category_ids: tuple[int, ...] = ()
    account_id: int | None = None
    transaction_type: TransactionType | None = None
    include_children: bool = False
    parent_transaction_id: int | None = None


@dataclass(frozen=True, slots=True)
class Budget:
    """Monthly spending limit for an expense category."""

    id: int
    category_id: int
    category_name: str
    month: str
    limit_amount: int


@dataclass(frozen=True, slots=True)
class BudgetStatus:
    """Calculated monthly budget consumption."""

    budget_id: int
    month: str
    category_id: int
    category_name: str
    limit_amount: int
    spent_amount: int
    remaining_amount: int
    usage_percent: float


@dataclass(frozen=True, slots=True)
class PlanGroup:
    """Group container for organizing future purchase plans."""

    id: int
    name: str
    description: str
    target_month: str | None
    is_archived: bool
    sort_order: int
    created_at: str
    updated_at: str


@dataclass(frozen=True, slots=True)
class PlanGroupSummary:
    """Aggregated counts and budget totals for a plan group."""

    group_id: int
    group_name: str
    description: str
    target_month: str | None
    is_archived: bool
    sort_order: int
    total_items: int
    planned_count: int
    bought_count: int
    skipped_count: int
    planned_min_total: int
    planned_max_total: int
    actual_spent_total: int


@dataclass(frozen=True, slots=True)
class PlanLink:
    """Purchase link reference attached to a purchase plan."""

    id: int
    plan_id: int
    title: str
    url: str
    listed_price: int | None
    is_primary: bool
    created_at: str


@dataclass(frozen=True, slots=True)
class NewPlan:
    """Validated payload for creating or updating a purchase plan."""

    group_id: int | None
    name: str
    quantity: int
    min_budget: int
    max_budget: int | None
    priority: PlanPriority
    category_id: int | None = None
    account_id: int | None = None
    target_date: date | None = None
    note: str = ""
    status: PlanStatus = "planned"
    actual_price: int | None = None
    purchased_at: date | None = None
    transaction_id: int | None = None


@dataclass(frozen=True, slots=True)
class Plan:
    """Future purchase plan item with joined metadata and link summary."""

    id: int
    group_id: int | None
    group_name: str | None
    name: str
    quantity: int
    min_budget: int
    max_budget: int | None
    actual_price: int | None
    status: PlanStatus
    priority: PlanPriority
    category_id: int | None
    category_name: str | None
    account_id: int | None
    account_name: str | None
    transaction_id: int | None
    target_date: date | None
    purchased_at: date | None
    note: str
    link_count: int
    primary_link: str | None
    created_at: str
    updated_at: str

    @property
    def effective_max_budget(self) -> int:
        """Upper budget bound, falling back to `min_budget` when max is unset."""
        return self.min_budget if self.max_budget is None else self.max_budget

    @property
    def budget_variance(self) -> int | None:
        """Difference between `actual_price` and upper budget when bought."""
        if self.status != "bought" or self.actual_price is None:
            return None
        return self.actual_price - self.effective_max_budget


@dataclass(frozen=True, slots=True)
class PlanFilter:
    """Query criteria for filtering purchase plans."""

    group_id: int | None = None
    status: PlanStatus | None = None
    priority: PlanPriority | None = None
    search: str | None = None
    include_archived_groups: bool = False


@dataclass(frozen=True, slots=True)
class MonthlySummary:
    """Aggregated cashflow report for a single calendar month."""

    month: date
    opening_balance: int
    total_income: int
    total_expense: int
    expense_by_category: tuple[tuple[str, int], ...]
    income_by_category: tuple[tuple[str, int], ...]
    daily_average_expense: int
    account_balances: tuple[AccountBalance, ...]
    budget_statuses: tuple[BudgetStatus, ...]

    @property
    def net_cashflow(self) -> int:
        """Net income minus expense within the month."""
        return self.total_income - self.total_expense

    @property
    def closing_balance(self) -> int:
        """Cumulative balance at the end of the month."""
        return self.opening_balance + self.net_cashflow

    @property
    def estimated_days_remaining(self) -> int | None:
        """Estimated days the closing balance lasts at the current daily spend rate."""
        if self.daily_average_expense <= 0 or self.closing_balance <= 0:
            return None
        return self.closing_balance // self.daily_average_expense


@dataclass(frozen=True, slots=True)
class Track:
    """Virtual analytics group containing zero or more existing categories."""

    id: int
    name: str
    description: str
    sort_order: int
    category_ids: tuple[int, ...]
    created_at: str
    updated_at: str


@dataclass(frozen=True, slots=True)
class TrackCategoryMetric:
    """Aggregated metric for a single category inside a track period."""

    category_id: int
    category_name: str
    category_type: CategoryType
    is_active: bool
    total_amount: int
    transaction_count: int
    share_percent: float
    color_slot: int


@dataclass(frozen=True, slots=True)
class TrackCardSummary:
    """Card-level summary and category breakdown for a transaction track."""

    track: Track
    period: TrackPeriod
    date_from: date | None
    date_to: date | None
    prev_date_from: date | None
    prev_date_to: date | None
    category_mode: TrackCategoryMode
    total_income: int
    total_expense: int
    net_amount: int
    headline_amount: int
    previous_headline_amount: int | None
    trend_percent: float | None
    transaction_count: int
    category_metrics: tuple[TrackCategoryMetric, ...]


@dataclass(frozen=True, slots=True)
class TrackTimePoint:
    """Single daily or monthly bucket point for a track trend chart."""

    label: str
    income_amount: int
    expense_amount: int
    total_amount: int


@dataclass(frozen=True, slots=True)
class TrackDetail:
    """Detailed analytics payload for a single track screen or CLI view."""

    summary: TrackCardSummary
    time_series: tuple[TrackTimePoint, ...]
    average_amount: int
    average_label: str
    transactions: tuple[Transaction, ...]


@dataclass(frozen=True, slots=True)
class BackupRecord:
    """Metadata describing a SQLite backup file."""

    path: Path
    filename: str
    kind: BackupKind
    created_at: datetime
    size_bytes: int
