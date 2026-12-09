"""Monthly summary and account balances screen."""

from __future__ import annotations

from rich.console import Group
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Static

from ngkos_cli.cli.render import (
    render_account_balances,
    render_budgets_table,
    render_category_breakdown,
    render_monthly_summary,
)
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.utils.dates import month_name, shift_month, start_of_month


class SummaryScreen(NgkosBaseScreen):
    """Displays account balances, monthly cashflow, category breakdown, and budgets."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "back", "Kembali", show=False),
        Binding("b", "shift_month(-1)", "Bulan lalu", show=False),
        Binding("n", "shift_month(1)", "Bulan depan", show=False),
        Binding("t", "current_month", "Bulan ini", show=False),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static("Ringkasan & Saldo", id="title")
            with Horizontal(id="month-nav"):
                yield LabelButton("‹", id="prev-month")
                yield Static(id="month-label")
                yield LabelButton("›", id="next-month")
                yield LabelButton("Bulan ini", id="current-month")
            with VerticalScroll(id="scroll"):
                yield Static(id="account-balances")
                yield Static(id="summary")
                yield Static(id="category-breakdown")
                yield Static(id="budget-summary")
        yield Static("b/n bulan · t bulan ini · esc kembali · q keluar", id="hint")

    def on_mount(self) -> None:
        self.refresh_view()

    def on_screen_resume(self) -> None:
        self.refresh_view()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "prev-month":
            self.action_shift_month(-1)
        elif event.button.id == "next-month":
            self.action_shift_month(1)
        elif event.button.id == "current-month":
            self.action_current_month()

    def refresh_view(self) -> None:
        """Reload monthly summary, account balances, and category breakdown."""
        month = self.ngkos.active_month
        summary = self.service.get_monthly_summary(month)
        current_month = start_of_month(self.service.today())
        theme = self.active_theme
        success = theme.success or "green"
        error = theme.error or "red"
        warning = theme.warning or "yellow"

        self.query_one("#month-label", Static).update(month_name(month))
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
        self.query_one("#category-breakdown", Static).update(
            Group(
                render_category_breakdown(
                    summary,
                    framed=False,
                    bar_color=error,
                )
            )
        )
        budget_widget = self.query_one("#budget-summary", Static)
        if summary.budget_statuses:
            budget_widget.display = True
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
            budget_widget.display = False

    def action_shift_month(self, offset: int) -> None:
        self.ngkos.active_month = shift_month(self.ngkos.active_month, offset)
        self.refresh_view()

    def action_current_month(self) -> None:
        self.ngkos.active_month = start_of_month(self.service.today())
        self.refresh_view()
