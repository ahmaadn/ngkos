"""Shared Rich renderables for CLI and minimalist TUI screens."""

from __future__ import annotations

from collections.abc import Sequence

from rich.console import RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from ngkos_cli import config
from ngkos_cli.domain.models import (
    AccountBalance,
    BudgetStatus,
    Category,
    MonthlySummary,
    Plan,
    PlanGroupSummary,
    PlanLink,
    RecurringBillStatus,
    Transaction,
)
from ngkos_cli.utils.dates import format_date, month_name
from ngkos_cli.utils.formatting import format_rupiah, format_signed_rupiah

ACCOUNT_TYPE_LABELS: dict[str, str] = {
    "cash": "Tunai",
    "bank": "Bank",
    "ewallet": "E-Wallet",
}

PLAN_STATUS_LABELS: dict[str, str] = {
    "planned": "Rencana",
    "bought": "Dibeli",
    "skipped": "Batal",
}

PLAN_PRIORITY_LABELS: dict[str, str] = {
    "low": "Rendah",
    "medium": "Sedang",
    "high": "Tinggi",
}


def format_budget_range(min_budget: int, max_budget: int | None) -> str:
    """Format min-max budget range concisely in Rupiah."""
    if min_budget == 0 and max_budget is None:
        return "-"
    if max_budget is None:
        return f">= {format_rupiah(min_budget)}"
    if min_budget == max_budget:
        return format_rupiah(min_budget)
    return f"{format_rupiah(min_budget)} - {format_rupiah(max_budget)}"


def build_transaction_cells(
    tx: Transaction,
    *,
    income_style: str = "green",
    expense_style: str = "red",
    transfer_style: str = "cyan",
) -> tuple[Text, ...]:
    """Return formatted Rich `Text` cells for a transaction row."""
    if tx.type == "income":
        amount_style = income_style
        category_label = tx.category_name or "-"
        account_label = tx.account_name
    elif tx.type == "expense":
        amount_style = expense_style
        category_label = tx.category_name or "-"
        account_label = tx.account_name
    else:
        amount_style = transfer_style
        category_label = "Transfer"
        account_label = f"{tx.account_name} -> {tx.to_account_name or '?'}"

    return (
        Text(format_date(tx.transaction_date)),
        Text(account_label),
        Text(category_label),
        Text(
            format_signed_rupiah(tx.amount, tx.type),
            style=amount_style,
            justify="right",
        ),
        Text(tx.note, style="dim"),
    )


def render_transactions_table(
    transactions: Sequence[Transaction], title: str
) -> Table:
    """Render a Rich table of transactions for CLI output."""
    table = Table(title=title, expand=True, header_style="bold cyan")
    table.add_column("#", justify="right", style="dim")
    table.add_column("Tanggal")
    table.add_column("Akun")
    table.add_column("Kategori")
    table.add_column("Nominal", justify="right")
    table.add_column("Catatan", overflow="fold")
    for tx in transactions:
        table.add_row(str(tx.id), *build_transaction_cells(tx))
    return table


def render_monthly_summary(
    summary: MonthlySummary,
    show_forecast: bool,
    *,
    framed: bool = True,
    success_color: str = "green",
    error_color: str = "red",
) -> RenderableType:
    """Render monthly balance & cashflow summary."""
    grid = Table.grid(padding=(0, 3))
    grid.add_column()
    grid.add_column(justify="right")

    grid.add_row("Saldo awal bulan", format_rupiah(summary.opening_balance))
    grid.add_row(
        Text("Pemasukan", style="green" if framed else ""),
        Text(
            format_rupiah(summary.total_income),
            style=success_color if not framed else "",
        ),
    )
    grid.add_row(
        Text("Pengeluaran", style="red" if framed else ""),
        Text(
            format_rupiah(summary.total_expense),
            style=error_color if not framed else "",
        ),
    )
    net_color = success_color if summary.net_cashflow >= 0 else error_color
    grid.add_row(
        "Arus kas bersih",
        Text(format_rupiah(summary.net_cashflow), style=net_color),
    )
    closing_color = f"bold {success_color if summary.closing_balance >= 0 else error_color}"
    grid.add_row(
        Text("Saldo akhir", style="bold"),
        Text(format_rupiah(summary.closing_balance), style=closing_color),
    )
    grid.add_row(
        "Rata-rata keluar/hari", format_rupiah(summary.daily_average_expense)
    )
    days_left = summary.estimated_days_remaining
    if show_forecast and days_left is not None:
        grid.add_row("Estimasi saldo cukup", f"{days_left} hari lagi")

    if not framed:
        return grid
    return Panel(
        grid,
        title=f"[b]{month_name(summary.month)}[/b]",
        border_style="cyan",
        expand=False,
    )


def render_category_breakdown(
    summary: MonthlySummary,
    *,
    framed: bool = True,
    bar_color: str = "red",
) -> RenderableType:
    """Render expense breakdown per category with horizontal bars."""
    if not summary.expense_by_category:
        return Text("Belum ada pengeluaran bulan ini.", style="dim")

    table = Table(
        title="Pengeluaran per kategori",
        header_style="bold cyan" if framed else "bold",
        title_style="bold",
        box=None if not framed else Table().box,
    )
    table.add_column("Kategori")
    table.add_column("Nominal", justify="right")
    table.add_column("%", justify="right")
    table.add_column("", no_wrap=True)

    for cat_name, amount in summary.expense_by_category:
        share = amount / summary.total_expense if summary.total_expense > 0 else 0.0
        bar = Text(
            "█" * max(1, round(share * config.CHART_BAR_WIDTH)),
            style=bar_color,
        )
        table.add_row(
            Text(cat_name),
            Text(format_rupiah(amount)),
            Text(f"{share:.0%}"),
            bar,
        )
    return table


def render_account_balances(
    balances: Sequence[AccountBalance],
    *,
    framed: bool = True,
    show_status: bool = False,
    success_color: str = "green",
    error_color: str = "red",
) -> RenderableType:
    """Render active (or all) account balances and total balance."""
    if not balances:
        return Text("Belum ada akun yang terdaftar.", style="dim")

    table = Table(
        title="Saldo akun",
        header_style="bold cyan" if framed else "bold",
        title_style="bold",
        box=None if not framed else Table().box,
    )
    table.add_column("#", justify="right", style="dim")
    table.add_column("Akun")
    table.add_column("Tipe")
    table.add_column("Saldo Awal", justify="right")
    table.add_column("Saldo Saat Ini", justify="right")
    if show_status:
        table.add_column("Status")

    total = 0
    for acc in balances:
        if acc.is_active:
            total += acc.current_balance
        bal_color = success_color if acc.current_balance >= 0 else error_color
        row: list[Text | str] = [
            str(acc.id),
            Text(acc.name),
            Text(ACCOUNT_TYPE_LABELS.get(acc.type, acc.type), style="dim"),
            Text(format_rupiah(acc.initial_balance), style="dim"),
            Text(format_rupiah(acc.current_balance), style=f"bold {bal_color}"),
        ]
        if show_status:
            row.append(
                Text(
                    "Aktif" if acc.is_active else "Nonaktif",
                    style=success_color if acc.is_active else "dim",
                )
            )
        table.add_row(*row)

    total_color = success_color if total >= 0 else error_color
    footer_row: list[Text | str] = [
        "",
        Text("Total (Aktif)", style="bold"),
        "",
        "",
        Text(format_rupiah(total), style=f"bold {total_color}"),
    ]
    if show_status:
        footer_row.append("")
    table.add_section()
    table.add_row(*footer_row)
    return table


def render_budgets_table(
    statuses: Sequence[BudgetStatus],
    *,
    framed: bool = True,
    success_color: str = "green",
    warning_color: str = "yellow",
    error_color: str = "red",
) -> RenderableType:
    """Render monthly budget progress table."""
    if not statuses:
        return Text("Belum ada anggaran yang diatur untuk bulan ini.", style="dim")

    table = Table(
        title=f"Anggaran bulan {statuses[0].month}",
        header_style="bold cyan" if framed else "bold",
        title_style="bold",
        box=None if not framed else Table().box,
    )
    table.add_column("Kategori")
    table.add_column("Batas", justify="right")
    table.add_column("Terpakai", justify="right")
    table.add_column("Sisa", justify="right")
    table.add_column("Pakai %", justify="right")

    for item in statuses:
        if item.usage_percent >= 100.0:
            pct_style = f"bold {error_color}"
        elif item.usage_percent >= config.BUDGET_WARNING_PERCENT:
            pct_style = f"bold {warning_color}"
        else:
            pct_style = success_color

        rem_style = error_color if item.remaining_amount < 0 else success_color
        table.add_row(
            Text(item.category_name),
            Text(format_rupiah(item.limit_amount)),
            Text(format_rupiah(item.spent_amount)),
            Text(format_rupiah(item.remaining_amount), style=rem_style),
            Text(f"{item.usage_percent:.1f}%", style=pct_style),
        )
    return table


def render_bills_table(
    statuses: Sequence[RecurringBillStatus],
    *,
    framed: bool = True,
    success_color: str = "green",
    warning_color: str = "yellow",
) -> RenderableType:
    """Render recurring bills and their payment status for the month."""
    if not statuses:
        return Text("Belum ada tagihan rutin.", style="dim")

    table = Table(
        title=f"Tagihan rutin ({statuses[0].month})",
        header_style="bold cyan" if framed else "bold",
        title_style="bold",
        box=None if not framed else Table().box,
    )
    table.add_column("#", justify="right", style="dim")
    table.add_column("Nama")
    table.add_column("Jatuh Tempo", justify="right")
    table.add_column("Kategori")
    table.add_column("Akun Default")
    table.add_column("Nominal", justify="right")
    table.add_column("Status")

    for item in statuses:
        bill = item.bill
        if not bill.is_active:
            status_text = Text("Nonaktif", style="dim")
        elif item.is_paid:
            paid_info = (
                f"Lunas ({format_date(item.paid_date)})"
                if item.paid_date
                else "Lunas"
            )
            status_text = Text(paid_info, style=success_color)
        else:
            status_text = Text("Belum bayar", style=warning_color)

        table.add_row(
            str(bill.id),
            Text(bill.name),
            Text(f"Tgl {bill.due_day:02d}"),
            Text(bill.category_name),
            Text(bill.default_account_name or "-", style="dim"),
            Text(format_rupiah(bill.amount)),
            status_text,
        )
    return table


def render_categories_table(
    categories: Sequence[Category], *, framed: bool = True
) -> RenderableType:
    """Render categories list table."""
    if not categories:
        return Text("Belum ada kategori.", style="dim")

    table = Table(
        title="Daftar kategori",
        header_style="bold cyan" if framed else "bold",
        title_style="bold",
        box=None if not framed else Table().box,
    )
    table.add_column("#", justify="right", style="dim")
    table.add_column("Nama")
    table.add_column("Tipe")
    table.add_column("Status")

    for cat in categories:
        type_label = "Pemasukan" if cat.type == "income" else "Pengeluaran"
        type_style = "green" if cat.type == "income" else "red"
        status_text = Text(
            "Aktif" if cat.is_active else "Nonaktif",
            style="green" if cat.is_active else "dim",
        )
        table.add_row(
            str(cat.id),
            Text(cat.name),
            Text(type_label, style=type_style),
            status_text,
        )
    return table


def render_plan_groups_table(
    summaries: Sequence[PlanGroupSummary],
    *,
    framed: bool = True,
    success_color: str = "green",
    warning_color: str = "yellow",
) -> RenderableType:
    """Render purchase plan groups summary table."""
    if not summaries:
        return Text("Belum ada grup plan pembelian.", style="dim")

    table = Table(
        title="Grup Rencana Pembelian",
        header_style="bold cyan" if framed else "bold",
        title_style="bold",
        box=None if not framed else Table().box,
    )
    table.add_column("#", justify="right", style="dim")
    table.add_column("Grup")
    table.add_column("Target", justify="center")
    table.add_column("Rencana", justify="right")
    table.add_column("Dibeli", justify="right")
    table.add_column("Batal", justify="right")
    table.add_column("Est. Budget", justify="right")
    table.add_column("Terbeli", justify="right")
    table.add_column("Status")

    for grp in summaries:
        est_text = (
            "-"
            if grp.planned_count == 0
            else format_budget_range(grp.planned_min_total, grp.planned_max_total)
        )
        spent_text = "-" if grp.actual_spent_total == 0 else format_rupiah(grp.actual_spent_total)
        status_text = Text(
            "Arsip" if grp.is_archived else "Aktif",
            style="dim" if grp.is_archived else success_color,
        )
        table.add_row(
            str(grp.group_id),
            Text(grp.group_name),
            Text(grp.target_month or "-", style="dim"),
            Text(str(grp.planned_count), style=warning_color if grp.planned_count else "dim"),
            Text(str(grp.bought_count), style=success_color if grp.bought_count else "dim"),
            Text(str(grp.skipped_count), style="dim"),
            Text(est_text),
            Text(spent_text, style=success_color if grp.actual_spent_total else "dim"),
            status_text,
        )
    return table


def render_plans_table(
    plans: Sequence[Plan],
    *,
    framed: bool = True,
    success_color: str = "green",
    warning_color: str = "yellow",
    error_color: str = "red",
) -> RenderableType:
    """Render future purchase plans table."""
    if not plans:
        return Text("Belum ada rencana pembelian.", style="dim")

    table = Table(
        title="Rencana Pembelian",
        expand=True,
        header_style="bold cyan" if framed else "bold",
        title_style="bold",
        box=None if not framed else Table().box,
    )
    table.add_column("#", justify="right", style="dim")
    table.add_column("Grup")
    table.add_column("Item")
    table.add_column("Budget (Min-Max)", justify="right")
    table.add_column("Harga Beli", justify="right")
    table.add_column("Status")
    table.add_column("Prioritas")
    table.add_column("Link", justify="right")

    for item in plans:
        if item.status == "bought":
            status_text = Text("Dibeli", style=success_color)
        elif item.status == "skipped":
            status_text = Text("Batal", style="dim")
        else:
            status_text = Text("Rencana", style=warning_color)

        prio_style = (
            error_color
            if item.priority == "high"
            else ("dim" if item.priority == "low" else "")
        )
        qty_prefix = f"{item.quantity}x " if item.quantity > 1 else ""
        actual_text = (
            "-"
            if item.actual_price is None
            else format_rupiah(item.actual_price)
        )
        table.add_row(
            str(item.id),
            Text(item.group_name or "Tanpa Grup", style="dim"),
            Text(f"{qty_prefix}{item.name}"),
            Text(format_budget_range(item.min_budget, item.max_budget)),
            Text(actual_text, style=success_color if item.actual_price else "dim"),
            status_text,
            Text(PLAN_PRIORITY_LABELS.get(item.priority, item.priority), style=prio_style),
            Text(str(item.link_count), style="dim" if item.link_count == 0 else ""),
        )
    return table


def render_plan_links_table(
    links: Sequence[PlanLink], *, framed: bool = True, accent_color: str = "cyan"
) -> RenderableType:
    """Render purchase links attached to a plan."""
    if not links:
        return Text("Belum ada link pembelian.", style="dim")

    table = Table(
        title="Link Pembelian",
        expand=True,
        header_style="bold cyan" if framed else "bold",
        title_style="bold",
        box=None if not framed else Table().box,
    )
    table.add_column("#", justify="right", style="dim")
    table.add_column("Utama", justify="center")
    table.add_column("Label")
    table.add_column("Harga", justify="right")
    table.add_column("URL", overflow="fold")

    for link in links:
        table.add_row(
            str(link.id),
            Text("*" if link.is_primary else "", style=f"bold {accent_color}"),
            Text(link.title or "-", style="" if link.title else "dim"),
            Text("-" if link.listed_price is None else format_rupiah(link.listed_price)),
            Text(link.url),
        )
    return table


def render_plan_detail(
    plan: Plan,
    *,
    success_color: str = "green",
    warning_color: str = "yellow",
    error_color: str = "red",
) -> Table:
    """Render key-value detail grid for a single purchase plan."""
    grid = Table.grid(padding=(0, 3))
    grid.add_column(style="bold")
    grid.add_column()

    grid.add_row("Item", f"#{plan.id} {plan.name}" + (f" (x{plan.quantity})" if plan.quantity > 1 else ""))
    grid.add_row("Grup", plan.group_name or "Tanpa Grup")
    status_label = PLAN_STATUS_LABELS.get(plan.status, plan.status)
    status_color = (
        success_color
        if plan.status == "bought"
        else ("dim" if plan.status == "skipped" else warning_color)
    )
    grid.add_row("Status", Text(status_label, style=f"bold {status_color}"))
    grid.add_row("Prioritas", PLAN_PRIORITY_LABELS.get(plan.priority, plan.priority))
    grid.add_row("Budget (Min-Max)", format_budget_range(plan.min_budget, plan.max_budget))

    if plan.actual_price is not None:
        price_text = Text(format_rupiah(plan.actual_price), style=f"bold {success_color}")
        variance = plan.budget_variance
        if variance is not None and (plan.min_budget > 0 or plan.max_budget is not None):
            if variance > 0:
                price_text.append(f" (+{format_rupiah(variance)} di atas max)", style=error_color)
            elif variance < 0:
                price_text.append(f" (hemat {format_rupiah(-variance)})", style=success_color)
        grid.add_row("Harga waktu beli", price_text)
    if plan.purchased_at is not None:
        grid.add_row("Tanggal beli", plan.purchased_at.isoformat())
    if plan.target_date is not None:
        grid.add_row("Target tanggal", plan.target_date.isoformat())
    if plan.category_name is not None:
        grid.add_row("Kategori", plan.category_name)
    if plan.account_name is not None:
        grid.add_row("Akun rencana", plan.account_name)
    if plan.transaction_id is not None:
        grid.add_row("ID Transaksi", f"#{plan.transaction_id}")
    if plan.note:
        grid.add_row("Catatan", plan.note)
    return grid
