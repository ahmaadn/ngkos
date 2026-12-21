"""Export and JSON serialization helpers for ngkos."""

from __future__ import annotations

import csv
import json
import sys
import zipfile
from collections.abc import Sequence
from io import StringIO
from pathlib import Path
from typing import Any, TextIO
from xml.sax.saxutils import escape

from ngkos_cli import config
from ngkos_cli.config import ExportFormat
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
    Transaction,
)
from ngkos_cli.exceptions import InvalidInputError

EXPORT_HEADERS: tuple[str, ...] = (
    "id",
    "transaction_date",
    "type",
    "account",
    "to_account",
    "category",
    "recurring_bill",
    "amount",
    "note",
    "created_at",
    "parent_transaction_id",
)


def serialize_transaction(tx: Transaction) -> dict[str, Any]:
    """Convert a `Transaction` to a JSON-serializable dictionary."""
    return {
        "id": tx.id,
        "transaction_date": tx.transaction_date.isoformat(),
        "type": tx.type,
        "account_id": tx.account_id,
        "account": tx.account_name,
        "to_account_id": tx.to_account_id,
        "to_account": tx.to_account_name,
        "category_id": tx.category_id,
        "category": tx.category_name,
        "recurring_bill_id": tx.recurring_bill_id,
        "recurring_bill": tx.recurring_bill_name,
        "amount": tx.amount,
        "note": tx.note,
        "created_at": tx.created_at,
        "updated_at": tx.updated_at,
        "parent_transaction_id": tx.parent_transaction_id,
        "detail_count": tx.detail_count,
        "allocated_amount": tx.allocated_amount,
        "unallocated_amount": tx.unallocated_amount,
    }


def serialize_account(account: Account) -> dict[str, Any]:
    """Convert an `Account` to a JSON-serializable dictionary."""
    return {
        "id": account.id,
        "name": account.name,
        "type": account.type,
        "initial_balance": account.initial_balance,
        "is_active": account.is_active,
        "created_at": account.created_at,
    }


def serialize_account_balance(balance: AccountBalance) -> dict[str, Any]:
    """Convert an `AccountBalance` to a JSON-serializable dictionary."""
    return {
        "id": balance.id,
        "name": balance.name,
        "type": balance.type,
        "initial_balance": balance.initial_balance,
        "current_balance": balance.current_balance,
        "is_active": balance.is_active,
    }


def serialize_category(category: Category) -> dict[str, Any]:
    """Convert a `Category` to a JSON-serializable dictionary."""
    return {
        "id": category.id,
        "name": category.name,
        "type": category.type,
        "is_active": category.is_active,
    }


def serialize_budget_status(status: BudgetStatus) -> dict[str, Any]:
    """Convert a `BudgetStatus` to a JSON-serializable dictionary."""
    return {
        "budget_id": status.budget_id,
        "month": status.month,
        "category_id": status.category_id,
        "category": status.category_name,
        "limit_amount": status.limit_amount,
        "spent_amount": status.spent_amount,
        "remaining_amount": status.remaining_amount,
        "usage_percent": status.usage_percent,
    }


def serialize_bill(bill: RecurringBill) -> dict[str, Any]:
    """Convert a `RecurringBill` to a JSON-serializable dictionary."""
    return {
        "id": bill.id,
        "name": bill.name,
        "amount": bill.amount,
        "category_id": bill.category_id,
        "category": bill.category_name,
        "default_account_id": bill.default_account_id,
        "default_account": bill.default_account_name,
        "due_day": bill.due_day,
        "is_active": bill.is_active,
    }


def serialize_bill_status(status: RecurringBillStatus) -> dict[str, Any]:
    """Convert a `RecurringBillStatus` to a JSON-serializable dictionary."""
    return {
        **serialize_bill(status.bill),
        "month": status.month,
        "is_paid": status.is_paid,
        "paid_amount": status.paid_amount,
        "paid_date": None if status.paid_date is None else status.paid_date.isoformat(),
        "transaction_id": status.transaction_id,
    }


def serialize_monthly_summary(summary: MonthlySummary) -> dict[str, Any]:
    """Convert a `MonthlySummary` to a JSON-serializable dictionary."""
    return {
        "month": f"{summary.month:%Y-%m}",
        "opening_balance": summary.opening_balance,
        "total_income": summary.total_income,
        "total_expense": summary.total_expense,
        "net_cashflow": summary.net_cashflow,
        "closing_balance": summary.closing_balance,
        "daily_average_expense": summary.daily_average_expense,
        "estimated_days_remaining": summary.estimated_days_remaining,
        "expense_by_category": [
            {"category": name, "amount": amount} for name, amount in summary.expense_by_category
        ],
        "income_by_category": [
            {"category": name, "amount": amount} for name, amount in summary.income_by_category
        ],
        "account_balances": [serialize_account_balance(acc) for acc in summary.account_balances],
        "budgets": [serialize_budget_status(b) for b in summary.budget_statuses],
    }


def serialize_plan_group(group: PlanGroup) -> dict[str, Any]:
    """Convert a `PlanGroup` to a JSON-serializable dictionary."""
    return {
        "id": group.id,
        "name": group.name,
        "description": group.description,
        "target_month": group.target_month,
        "is_archived": group.is_archived,
        "sort_order": group.sort_order,
        "created_at": group.created_at,
        "updated_at": group.updated_at,
    }


def serialize_plan_group_summary(summary: PlanGroupSummary) -> dict[str, Any]:
    """Convert a `PlanGroupSummary` to a JSON-serializable dictionary."""
    return {
        "group_id": summary.group_id,
        "name": summary.group_name,
        "description": summary.description,
        "target_month": summary.target_month,
        "is_archived": summary.is_archived,
        "sort_order": summary.sort_order,
        "total_items": summary.total_items,
        "planned_count": summary.planned_count,
        "bought_count": summary.bought_count,
        "skipped_count": summary.skipped_count,
        "planned_min_total": summary.planned_min_total,
        "planned_max_total": summary.planned_max_total,
        "actual_spent_total": summary.actual_spent_total,
    }


def serialize_plan_link(link: PlanLink) -> dict[str, Any]:
    """Convert a `PlanLink` to a JSON-serializable dictionary."""
    return {
        "id": link.id,
        "plan_id": link.plan_id,
        "title": link.title,
        "url": link.url,
        "listed_price": link.listed_price,
        "is_primary": link.is_primary,
        "created_at": link.created_at,
    }


def serialize_plan(plan: Plan, links: Sequence[PlanLink] | None = None) -> dict[str, Any]:
    """Convert a `Plan` (and optional links) to a JSON-serializable dictionary."""
    payload: dict[str, Any] = {
        "id": plan.id,
        "group_id": plan.group_id,
        "group_name": plan.group_name,
        "name": plan.name,
        "quantity": plan.quantity,
        "min_budget": plan.min_budget,
        "max_budget": plan.max_budget,
        "actual_price": plan.actual_price,
        "budget_variance": plan.budget_variance,
        "status": plan.status,
        "priority": plan.priority,
        "category_id": plan.category_id,
        "category_name": plan.category_name,
        "account_id": plan.account_id,
        "account_name": plan.account_name,
        "transaction_id": plan.transaction_id,
        "target_date": None if plan.target_date is None else plan.target_date.isoformat(),
        "purchased_at": (None if plan.purchased_at is None else plan.purchased_at.isoformat()),
        "note": plan.note,
        "link_count": plan.link_count,
        "primary_link": plan.primary_link,
        "created_at": plan.created_at,
        "updated_at": plan.updated_at,
    }
    if links is not None:
        payload["links"] = [serialize_plan_link(item) for item in links]
    return payload


def resolve_export_format(fmt: str | None, output_path: Path | None) -> ExportFormat:
    """Resolve export format from explicit flag, output extension, or default."""
    if fmt is not None and fmt.strip():
        normalized = fmt.strip().lower()
        if normalized not in config.EXPORT_FORMATS:
            raise InvalidInputError(
                f"Format ekspor '{fmt}' tidak valid. Pilihan: {', '.join(config.EXPORT_FORMATS)}"
            )
        return normalized  # type: ignore[return-value]

    if output_path is not None:
        ext = output_path.suffix.lower().lstrip(".")
        if ext in config.EXPORT_FORMATS:
            return ext  # type: ignore[return-value]

    return config.DEFAULT_EXPORT_FORMAT


def write_csv(target: TextIO, transactions: Sequence[Transaction]) -> None:
    """Write transactions as CSV into `target`."""
    writer = csv.writer(target)
    writer.writerow(EXPORT_HEADERS)
    for tx in transactions:
        writer.writerow(
            (
                tx.id,
                tx.transaction_date.isoformat(),
                tx.type,
                tx.account_name,
                tx.to_account_name or "",
                tx.category_name or "",
                tx.recurring_bill_name or "",
                tx.amount,
                tx.note,
                tx.created_at,
                tx.parent_transaction_id if tx.parent_transaction_id is not None else "",
            )
        )


def write_json(target: TextIO, transactions: Sequence[Transaction]) -> None:
    """Write transactions as formatted JSON array into `target`."""
    payload = [serialize_transaction(tx) for tx in transactions]
    json.dump(payload, target, ensure_ascii=False, indent=2)
    target.write("\n")


def _clean_xml_text(value: str) -> str:
    """Strip XML 1.0 disallowed control characters and escape entities."""
    filtered = "".join(ch for ch in value if ch in ("\t", "\n", "\r") or ord(ch) >= 0x20)
    return escape(filtered)


def _column_letter(index_1_based: int) -> str:
    """Convert 1-based column index to Excel column letters (e.g., 1 -> A)."""
    letters: list[str] = []
    num = index_1_based
    while num > 0:
        num, rem = divmod(num - 1, 26)
        letters.append(chr(65 + rem))
    return "".join(reversed(letters))


def write_xlsx(output_path: Path, transactions: Sequence[Transaction]) -> None:
    """Write transactions to a standard OOXML `.xlsx` file using Python stdlib only."""
    rows: list[tuple[Any, ...]] = [EXPORT_HEADERS]
    for tx in transactions:
        rows.append(
            (
                tx.id,
                tx.transaction_date.isoformat(),
                tx.type,
                tx.account_name,
                tx.to_account_name or "",
                tx.category_name or "",
                tx.recurring_bill_name or "",
                tx.amount,
                tx.note,
                tx.created_at,
                tx.parent_transaction_id if tx.parent_transaction_id is not None else "",
            )
        )

    col_widths = [len(h) + 2 for h in EXPORT_HEADERS]
    for row in rows[1:]:
        for idx, val in enumerate(row):
            col_widths[idx] = max(col_widths[idx], min(48, len(str(val)) + 2))

    cols_xml = "".join(
        f'<col min="{idx}" max="{idx}" width="{width}" customWidth="1"/>'
        for idx, width in enumerate(col_widths, start=1)
    )

    sheet_rows_xml: list[str] = []
    for row_idx, row in enumerate(rows, start=1):
        style_attr = ' s="1"' if row_idx == 1 else ""
        cells: list[str] = []
        for col_idx, val in enumerate(row, start=1):
            ref = f"{_column_letter(col_idx)}{row_idx}"
            if isinstance(val, int) and not isinstance(val, bool) and row_idx > 1:
                cells.append(f'<c r="{ref}"{style_attr}><v>{val}</v></c>')
            else:
                text = _clean_xml_text(str(val))
                cells.append(f'<c r="{ref}" t="inlineStr"{style_attr}><is><t>{text}</t></is></c>')
        sheet_rows_xml.append(f'<row r="{row_idx}">{"".join(cells)}</row>')

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Transactions" sheetId="1" r:id="rId1"/></sheets>'
        "</workbook>"
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        'Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
        "</Relationships>"
    )
    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2">'
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/></font>'
        "</fonts>"
        '<fills count="2">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        "</fills>"
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>'
        "</cellStyleXfs>"
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        "</cellXfs>"
        "</styleSheet>"
    )
    worksheet = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<cols>{cols_xml}</cols>"
        f"<sheetData>{''.join(sheet_rows_xml)}</sheetData>"
        "</worksheet>"
    )

    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        zf.writestr("xl/styles.xml", styles)
        zf.writestr("xl/worksheets/sheet1.xml", worksheet)


def export_transactions(
    transactions: Sequence[Transaction],
    *,
    fmt: str | None = None,
    output_path: Path | None = None,
    force: bool = False,
    stream: TextIO | None = None,
) -> tuple[ExportFormat, Path | None, str | None]:
    """Export transactions to a file or text stream.

    Returns `(resolved_format, written_path_or_none, text_payload_or_none)`.
    """
    resolved_fmt = resolve_export_format(fmt, output_path)

    if output_path is not None:
        resolved_path = output_path.expanduser().resolve()
        if resolved_path.exists() and not force:
            raise InvalidInputError(
                f"File '{resolved_path}' sudah ada. Gunakan --force untuk menimpa."
            )
        resolved_path.parent.mkdir(parents=True, exist_ok=True)
        if resolved_fmt == "csv":
            with resolved_path.open("w", newline="", encoding="utf-8-sig") as handle:
                write_csv(handle, transactions)
        elif resolved_fmt == "json":
            with resolved_path.open("w", encoding="utf-8") as handle:
                write_json(handle, transactions)
        else:
            write_xlsx(resolved_path, transactions)
        return resolved_fmt, resolved_path, None

    if resolved_fmt == "xlsx":
        raise InvalidInputError("Ekspor format xlsx membutuhkan target file (-o <nama_file.xlsx>).")

    buffer = StringIO()
    if resolved_fmt == "csv":
        write_csv(buffer, transactions)
    else:
        write_json(buffer, transactions)
    content = buffer.getvalue()
    target_stream = sys.stdout if stream is None else stream
    target_stream.write(content)
    return resolved_fmt, None, content
