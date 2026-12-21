"""Application settings screen with destructive data reset confirmation."""

from __future__ import annotations

from rich.table import Table
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Static

from ngkos_cli import config
from ngkos_cli.exceptions import NgkosError
from ngkos_cli.services.backup import is_auto_backup_enabled
from ngkos_cli.tui import messages
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.screens.confirm import ConfirmModal
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.utils.dates import start_of_month


class SettingsScreen(NgkosBaseScreen):
    """Settings screen exposing database info and full data reset."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "back", "Kembali", show=False),
        Binding("b", "backup_now", "Cadangkan sekarang", show=False),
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
                with Vertical(classes="card"):
                    yield Static(messages.BACKUP_SECTION_TITLE, classes="section-title")
                    yield Static(id="settings-backup-summary")
                yield Static("", id="status")
            with Horizontal(id="actions"):
                yield LabelButton(messages.BACKUP_NOW_BUTTON, id="backup-now")
                yield LabelButton("Reset semua data", id="reset-data", classes="danger")
                yield LabelButton("Kembali", id="back")
        yield Static(messages.BACKUP_HINT, id="hint")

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
        self._refresh_backup_summary()

    def _refresh_backup_summary(self) -> None:
        backup_dir = self.service.backups.resolve_backup_dir()
        backups = self.service.backups.list_backups(include_migration=False)
        auto_count = sum(1 for item in backups if item.kind == "auto")
        manual_count = sum(1 for item in backups if item.kind == "manual")
        latest_text = (
            backups[0].created_at.strftime("%Y-%m-%d %H:%M:%S")
            if backups
            else messages.BACKUP_LATEST_EMPTY
        )
        status_text = (
            messages.BACKUP_STATUS_ENABLED.format(
                hours=config.DEFAULT_AUTO_BACKUP_INTERVAL_HOURS,
                keep=config.DEFAULT_AUTO_BACKUP_KEEP_COUNT,
            )
            if is_auto_backup_enabled()
            else messages.BACKUP_STATUS_DISABLED
        )

        backup_grid = Table.grid(padding=(0, 3))
        backup_grid.add_column(style="bold")
        backup_grid.add_column()
        backup_grid.add_row("Status", status_text)
        backup_grid.add_row("Folder", str(backup_dir))
        backup_grid.add_row("Terakhir", latest_text)
        backup_grid.add_row(
            "Jumlah",
            messages.BACKUP_COUNTS_TEXT.format(auto_count=auto_count, manual_count=manual_count),
        )
        self.query_one("#settings-backup-summary", Static).update(backup_grid)

    def action_focus_next(self) -> None:
        self.focus_next()

    def action_focus_prev(self) -> None:
        self.focus_previous()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "backup-now":
            self.action_backup_now()
        elif event.button.id == "reset-data":
            self.action_reset_data()
        elif event.button.id == "back":
            self.action_back()

    def action_backup_now(self) -> None:
        """Create a manual SQLite backup immediately."""
        try:
            record = self.service.backups.create_backup(kind="manual")
        except NgkosError as err:
            self.notify(str(err), severity="error")
            return
        self._refresh_backup_summary()
        message = messages.NOTIFY_BACKUP_CREATED.format(filename=record.filename)
        success_color = self.active_theme.success or "green"
        self.query_one("#status", Static).update(Text(message, style=success_color))
        self.notify(message)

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
