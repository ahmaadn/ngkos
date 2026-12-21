"""SQLite row-to-domain-model mapping functions."""

from __future__ import annotations

import sqlite3
from datetime import date

from ngkos_cli.domain.models import (
    Account,
    AccountBalance,
    BudgetStatus,
    Category,
    Plan,
    PlanGroup,
    PlanGroupSummary,
    PlanLink,
    RecurringBill,
    Track,
    Transaction,
)

__all__ = (
    "row_to_account",
    "row_to_account_balance",
    "row_to_budget_status",
    "row_to_category",
    "row_to_plan",
    "row_to_plan_group",
    "row_to_plan_group_summary",
    "row_to_plan_link",
    "row_to_recurring_bill",
    "row_to_track",
    "row_to_transaction",
)


def row_to_account(row: sqlite3.Row) -> Account:
    """Map a SQLite row to an `Account` model."""
    return Account(
        id=int(row["id"]),
        name=str(row["name"]),
        type=row["type"],
        initial_balance=int(row["initial_balance"]),
        is_active=bool(row["is_active"]),
        created_at=str(row["created_at"]),
    )


def row_to_account_balance(row: sqlite3.Row) -> AccountBalance:
    """Map a SQLite row to an `AccountBalance` model."""
    return AccountBalance(
        id=int(row["id"]),
        name=str(row["name"]),
        type=row["type"],
        initial_balance=int(row["initial_balance"]),
        current_balance=int(row["current_balance"]),
        is_active=bool(row["is_active"]),
    )


def row_to_category(row: sqlite3.Row) -> Category:
    """Map a SQLite row to a `Category` model."""
    return Category(
        id=int(row["id"]),
        name=str(row["name"]),
        type=row["type"],
        is_active=bool(row["is_active"]),
    )


def row_to_transaction(row: sqlite3.Row) -> Transaction:
    """Map a SQLite row to a `Transaction` model."""
    keys = row.keys()
    parent_id = (
        None
        if "parent_transaction_id" not in keys or row["parent_transaction_id"] is None
        else int(row["parent_transaction_id"])
    )
    detail_count = (
        0 if "detail_count" not in keys or row["detail_count"] is None else int(row["detail_count"])
    )
    allocated_amount = (
        0
        if "allocated_amount" not in keys or row["allocated_amount"] is None
        else int(row["allocated_amount"])
    )
    matched_child_note = (
        None
        if "matched_child_note" not in keys or row["matched_child_note"] is None
        else str(row["matched_child_note"])
    )
    is_remainder = (
        False
        if "is_remainder" not in keys or row["is_remainder"] is None
        else bool(row["is_remainder"])
    )
    return Transaction(
        id=int(row["id"]),
        type=row["type"],
        amount=int(row["amount"]),
        account_id=int(row["account_id"]),
        account_name=str(row["account_name"]),
        to_account_id=(None if row["to_account_id"] is None else int(row["to_account_id"])),
        to_account_name=(None if row["to_account_name"] is None else str(row["to_account_name"])),
        category_id=None if row["category_id"] is None else int(row["category_id"]),
        category_name=(None if row["category_name"] is None else str(row["category_name"])),
        recurring_bill_id=(
            None if row["recurring_bill_id"] is None else int(row["recurring_bill_id"])
        ),
        recurring_bill_name=(
            None if row["recurring_bill_name"] is None else str(row["recurring_bill_name"])
        ),
        note=str(row["note"]),
        transaction_date=date.fromisoformat(row["transaction_date"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
        parent_transaction_id=parent_id,
        detail_count=detail_count,
        allocated_amount=allocated_amount,
        matched_child_note=matched_child_note,
        is_remainder=is_remainder,
    )


def row_to_budget_status(row: sqlite3.Row) -> BudgetStatus:
    """Map a SQLite row to a `BudgetStatus` model."""
    return BudgetStatus(
        budget_id=int(row["budget_id"]),
        month=str(row["month"]),
        category_id=int(row["category_id"]),
        category_name=str(row["category_name"]),
        limit_amount=int(row["limit_amount"]),
        spent_amount=int(row["spent_amount"]),
        remaining_amount=int(row["remaining_amount"]),
        usage_percent=float(row["usage_percent"]),
    )


def row_to_recurring_bill(row: sqlite3.Row) -> RecurringBill:
    """Map a SQLite row to a `RecurringBill` model."""
    return RecurringBill(
        id=int(row["id"]),
        name=str(row["name"]),
        amount=int(row["amount"]),
        category_id=int(row["category_id"]),
        category_name=str(row["category_name"]),
        default_account_id=(
            None if row["default_account_id"] is None else int(row["default_account_id"])
        ),
        default_account_name=(
            None if row["default_account_name"] is None else str(row["default_account_name"])
        ),
        due_day=int(row["due_day"]),
        is_active=bool(row["is_active"]),
    )


def row_to_plan_group(row: sqlite3.Row) -> PlanGroup:
    """Map a SQLite row to a `PlanGroup` model."""
    return PlanGroup(
        id=int(row["id"]),
        name=str(row["name"]),
        description=str(row["description"]),
        target_month=None if row["target_month"] is None else str(row["target_month"]),
        is_archived=bool(row["is_archived"]),
        sort_order=int(row["sort_order"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def row_to_plan_group_summary(row: sqlite3.Row) -> PlanGroupSummary:
    """Map a SQLite row to a `PlanGroupSummary` model."""
    return PlanGroupSummary(
        group_id=int(row["group_id"]),
        group_name=str(row["group_name"]),
        description=str(row["description"]),
        target_month=None if row["target_month"] is None else str(row["target_month"]),
        is_archived=bool(row["is_archived"]),
        sort_order=int(row["sort_order"]),
        total_items=int(row["total_items"]),
        planned_count=int(row["planned_count"]),
        bought_count=int(row["bought_count"]),
        skipped_count=int(row["skipped_count"]),
        planned_min_total=int(row["planned_min_total"]),
        planned_max_total=int(row["planned_max_total"]),
        actual_spent_total=int(row["actual_spent_total"]),
    )


def row_to_plan(row: sqlite3.Row) -> Plan:
    """Map a SQLite row to a `Plan` model."""
    return Plan(
        id=int(row["id"]),
        group_id=None if row["group_id"] is None else int(row["group_id"]),
        group_name=None if row["group_name"] is None else str(row["group_name"]),
        name=str(row["name"]),
        quantity=int(row["quantity"]),
        min_budget=int(row["min_budget"]),
        max_budget=None if row["max_budget"] is None else int(row["max_budget"]),
        actual_price=None if row["actual_price"] is None else int(row["actual_price"]),
        status=row["status"],
        priority=row["priority"],
        category_id=None if row["category_id"] is None else int(row["category_id"]),
        category_name=(None if row["category_name"] is None else str(row["category_name"])),
        account_id=None if row["account_id"] is None else int(row["account_id"]),
        account_name=None if row["account_name"] is None else str(row["account_name"]),
        transaction_id=(None if row["transaction_id"] is None else int(row["transaction_id"])),
        target_date=(
            None if row["target_date"] is None else date.fromisoformat(str(row["target_date"]))
        ),
        purchased_at=(
            None if row["purchased_at"] is None else date.fromisoformat(str(row["purchased_at"]))
        ),
        note=str(row["note"]),
        link_count=int(row["link_count"]),
        primary_link=None if row["primary_link"] is None else str(row["primary_link"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def row_to_plan_link(row: sqlite3.Row) -> PlanLink:
    """Map a SQLite row to a `PlanLink` model."""
    return PlanLink(
        id=int(row["id"]),
        plan_id=int(row["plan_id"]),
        title=str(row["title"]),
        url=str(row["url"]),
        listed_price=None if row["listed_price"] is None else int(row["listed_price"]),
        is_primary=bool(row["is_primary"]),
        created_at=str(row["created_at"]),
    )


def row_to_track(row: sqlite3.Row, category_ids: tuple[int, ...]) -> Track:
    """Map a SQLite row and its linked category IDs to a `Track` model."""
    return Track(
        id=int(row["id"]),
        name=str(row["name"]),
        description=str(row["description"]),
        sort_order=int(row["sort_order"]),
        category_ids=category_ids,
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )
