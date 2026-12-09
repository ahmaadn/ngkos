"""Application settings screen with destructive data reset confirmation."""

from __future__ import annotations

from rich.table import Table
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Static

from ngkos_cli.exceptions import NgkosError
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.screens.confirm import ConfirmModal
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.utils.dates import start_of_month


class SettingsScreen(NgkosBaseScreen):
    """Settings screen exposing database info and full data reset."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "back", "Kembali", show=False),
        Binding("r", "reset_data", "Reset semua data", show=False),
        Binding("left", "focus_prev", "", show=False),
        Binding("right", "focus_next", "", show=False),
        Binding("up", "focus_prev", "", show=False),
        Binding("down", "focus_next", "", show=False),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static("Pengaturan", id="title")
            yield Static(id="subtitle")
            with VerticalScroll(id="scroll"):
                with Vertical(classes="card"):
                    yield Static("Ringkasan Data", classes="section-title")
                    yield Static(id="settings-summary")
                yield Static("", id="status")
            with Horizontal(id="actions"):
                yield LabelButton("Reset semua data", id="reset-data", classes="danger")
                yield LabelButton("Kembali", id="back")
        yield Static("r reset semua data · esc kembali · q keluar", id="hint")

    def on_mount(self) -> None:
        self.refresh_view()
        self.query_one("#back", LabelButton).focus()

    def on_screen_resume(self) -> None:
        self.refresh_view()

    def refresh_view(self) -> None:
        """Refresh database location and record counts."""
        self.query_one("#subtitle", Static).update(f"Database: {self.service.db_path}")

        tx_count = len(self.service.list_transactions())
        account_count = len(self.service.list_accounts(include_inactive=True))
        category_count = len(self.service.list_categories(include_inactive=True))
        bill_count = len(self.service.list_recurring_bills(include_inactive=True))
        plan_count = len(self.service.list_plans(include_archived_groups=True))

        grid = Table.grid(padding=(0, 3))
        grid.add_column(style="bold")
        grid.add_column(justify="right")
        grid.add_row("Transaksi", str(tx_count))
        grid.add_row("Akun", str(account_count))
        grid.add_row("Kategori", str(category_count))
        grid.add_row("Tagihan rutin", str(bill_count))
        grid.add_row("Rencana pembelian", str(plan_count))

        self.query_one("#settings-summary", Static).update(grid)

    def action_focus_next(self) -> None:
        self.focus_next()

    def action_focus_prev(self) -> None:
        self.focus_previous()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "reset-data":
            self.action_reset_data()
        elif event.button.id == "back":
            self.action_back()

    def action_reset_data(self) -> None:
        """Show confirmation modal before resetting all database records."""

        def on_confirmed(accepted: bool | None) -> None:
            if not accepted:
                return
            try:
                self.service.reset_all_data()
            except NgkosError as err:
                self.notify(str(err), severity="error")
                return
            self.ngkos.active_month = start_of_month(self.service.today())
            self.refresh_view()
            success_color = self.active_theme.success or "green"
            self.query_one("#status", Static).update(
                Text("Semua data berhasil direset.", style=success_color)
            )
            self.notify("Semua data berhasil direset.")

        self.app.push_screen(
            ConfirmModal(
                "Reset semua data?\n\n"
                "Semua transaksi, anggaran, tagihan, rencana, akun, dan kategori "
                "akan dihapus permanen.",
                confirm_label="Reset (y)",
            ),
            on_confirmed,
        )
