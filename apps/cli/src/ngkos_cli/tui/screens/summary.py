"""Monthly summary and account balances screen."""

from __future__ import annotations

from rich.console import Group
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Static

from ngkos_cli.cli.render import (
    render_account_balances,
    render_budgets_table,
    render_category_breakdown,
    render_monthly_summary,
)
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.widgets.expense_sparkline import ExpenseSparkline
from ngkos_cli.tui.widgets.month_nav import MonthNav
from ngkos_cli.utils.dates import month_name, shift_month, start_of_month


class SummaryScreen(NgkosBaseScreen):
    """Displays account balances, monthly cashflow, category breakdown, and budgets."""

    CSS = """
    SummaryScreen #summary-top {
        layout: grid;
        grid-size: 2;
        grid-columns: 1fr 1fr;
        grid-gutter: 0 2;
        height: auto;
        margin-bottom: 1;
    }
    SummaryScreen #balances-card, SummaryScreen #cashflow-card {
        height: 100%;
        margin-bottom: 0;
    }
    """

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "back", "Kembali", show=False),
        Binding("b", "shift_month(-1)", "Bulan lalu", show=False),
        Binding("n", "shift_month(1)", "Bulan depan", show=False),
        Binding("t", "current_month", "Bulan ini", show=False),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static("Ringkasan & Saldo", id="title")
            yield MonthNav()
            yield Static(id="empty")
            with VerticalScroll(id="scroll"):
                with Horizontal(id="summary-top"):
                    with Vertical(id="balances-card", classes="card"):
                        yield Static("Saldo Akun", classes="section-title")
                        yield Static(id="account-balances")
                    with Vertical(id="cashflow-card", classes="card"):
                        yield Static("Arus Kas Bulanan", classes="section-title")
                        yield Static(id="summary")
                with Vertical(id="trend-card", classes="card"):
                    yield Static("Tren Pengeluaran Harian", classes="section-title")
                    yield ExpenseSparkline(id="expense-sparkline")
                with Vertical(id="categories-card", classes="card"):
                    yield Static("Pengeluaran per Kategori", classes="section-title")
                    yield Static(id="category-breakdown")
                with Vertical(id="budgets-card", classes="card"):
                    yield Static("Anggaran Bulanan", classes="section-title")
                    yield Static(id="budget-summary")
        yield Static("b/n bulan · t bulan ini · esc kembali · q keluar", id="hint")

    def on_mount(self) -> None:
        self.refresh_view()

    def on_screen_resume(self) -> None:
        self.refresh_view()

    def on_month_nav_month_changed(self, event: MonthNav.MonthChanged) -> None:
        event.stop()
        if event.offset is None:
            self.action_current_month()
        else:
            self.action_shift_month(event.offset)

    def refresh_view(self) -> None:
        """Reload monthly summary, account balances, and category breakdown."""
        month = self.ngkos.active_month
        summary = self.service.get_monthly_summary(month)
        current_month = start_of_month(self.service.today())
        theme = self.active_theme
        success = theme.success or "green"
        error = theme.error or "red"
        warning = theme.warning or "yellow"

        self.query_one(MonthNav).set_month(month)
        self.query_one("#account-balances", Static).update(
            render_account_balances(
                summary.account_balances,
                framed=False,
                success_color=success,
                error_color=error,
            )
        )
        self.query_one("#summary", Static).update(
            render_monthly_summary(
                summary,
                show_forecast=(month == current_month),
                framed=False,
                success_color=success,
                error_color=error,
            )
        )
        month_transactions = self.service.list_month_transactions(month)
        empty_widget = self.query_one("#empty", Static)
        if not month_transactions and not summary.budget_statuses:
            empty_widget.display = True
            empty_widget.update(
                Text(f"Belum ada data transaksi atau anggaran pada {month_name(month)}.")
            )
        else:
            empty_widget.display = False

        self.query_one("#expense-sparkline", ExpenseSparkline).update_from_transactions(
            month, month_transactions
        )
        self.query_one("#category-breakdown", Static).update(
            Group(
                render_category_breakdown(
                    summary,
                    framed=False,
                    bar_color=error,
                )
            )
        )
        budgets_card = self.query_one("#budgets-card", Vertical)
        budget_widget = self.query_one("#budget-summary", Static)
        if summary.budget_statuses:
            budgets_card.display = True
            budget_widget.update(
                render_budgets_table(
                    summary.budget_statuses,
                    framed=False,
                    success_color=success,
                    warning_color=warning,
                    error_color=error,
                )
            )
        else:
            budgets_card.display = False

    def action_shift_month(self, offset: int) -> None:
        self.ngkos.active_month = shift_month(self.ngkos.active_month, offset)
        self.refresh_view()

    def action_current_month(self) -> None:
        self.ngkos.active_month = start_of_month(self.service.today())
        self.refresh_view()
