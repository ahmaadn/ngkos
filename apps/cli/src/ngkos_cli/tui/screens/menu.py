"""Minimalist main menu screen."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.widgets import Button, Static

from ngkos_cli.config import TransactionType
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.utils.dates import month_name
from ngkos_cli.utils.formatting import format_rupiah


class MenuScreen(NgkosBaseScreen):
    """Main vertical navigation menu screen."""

    CSS = """
    MenuScreen #title {
        margin-bottom: 0;
    }
    LabelButton.menu {
        width: 100%;
    }
    """

    BINDINGS = [  # noqa: RUF012
        Binding("a", "record('expense')", "Pengeluaran", show=False),
        Binding("i", "record('income')", "Pemasukan", show=False),
        Binding("f", "record('transfer')", "Transfer", show=False),
        Binding("r", "summary", "Ringkasan", show=False),
        Binding("t", "transactions", "Transaksi", show=False),
        Binding("b", "budgets", "Anggaran", show=False),
        Binding("g", "bills", "Tagihan", show=False),
        Binding("p", "plans", "Rencana", show=False),
        Binding("k", "accounts", "Akun", show=False),
        Binding("c", "categories", "Kategori", show=False),
        Binding("x", "export", "Ekspor", show=False),
        Binding("s", "settings", "Pengaturan", show=False),
        Binding("up", "focus_prev", "", show=False),
        Binding("down", "focus_next", "", show=False),
    ]

    def compose(self) -> ComposeResult:
        yield Static("ngkos", id="title")
        yield Static(id="subtitle")
        with Vertical(id="menu"):
            yield LabelButton("Catat pengeluaran", id="menu-expense", classes="menu")
            yield LabelButton("Catat pemasukan", id="menu-income", classes="menu")
            yield LabelButton("Catat transfer", id="menu-transfer", classes="menu")
            yield LabelButton("Ringkasan & saldo", id="menu-summary", classes="menu")
            yield LabelButton("Transaksi", id="menu-transactions", classes="menu")
            yield LabelButton("Anggaran bulanan", id="menu-budgets", classes="menu")
            yield LabelButton("Tagihan rutin", id="menu-bills", classes="menu")
            yield LabelButton("Rencana pembelian", id="menu-plans", classes="menu")
            yield LabelButton("Akun", id="menu-accounts", classes="menu")
            yield LabelButton("Kategori", id="menu-categories", classes="menu")
            yield LabelButton("Ekspor data", id="menu-export", classes="menu")
            yield LabelButton("Pengaturan", id="menu-settings", classes="menu")
            yield LabelButton("Keluar", id="menu-quit", classes="menu")
        yield Static("↑↓ pilih · enter buka · q keluar", id="hint")

    def on_mount(self) -> None:
        self.refresh_view()
        self.query_one("#menu-expense", LabelButton).focus()

    def on_screen_resume(self) -> None:
        self.refresh_view()

    def refresh_view(self) -> None:
        """Refresh active month and live total balance in the subtitle."""
        month = self.ngkos.active_month
        total_balance = self.service.get_total_balance()
        theme = self.active_theme
        balance_color = (theme.success or "green") if total_balance >= 0 else (theme.error or "red")
        subtitle = Text(f"{month_name(month)} · total saldo ")
        subtitle.append(format_rupiah(total_balance), style=f"bold {balance_color}")
        self.query_one("#subtitle", Static).update(subtitle)

    def action_focus_next(self) -> None:
        self.focus_next()

    def action_focus_prev(self) -> None:
        self.focus_previous()

    def action_record(self, tx_type: TransactionType) -> None:
        self.ngkos.open_transaction_form(tx_type, on_saved=self.refresh_view)

    def action_summary(self) -> None:
        self.ngkos.open_summary()

    def action_transactions(self) -> None:
        self.ngkos.open_transactions()

    def action_budgets(self) -> None:
        self.ngkos.open_budgets()

    def action_bills(self) -> None:
        self.ngkos.open_bills()

    def action_plans(self) -> None:
        self.ngkos.open_plans()

    def action_accounts(self) -> None:
        self.ngkos.open_accounts()

    def action_categories(self) -> None:
        self.ngkos.open_categories()

    def action_export(self) -> None:
        self.ngkos.open_export()

    def action_settings(self) -> None:
        self.ngkos.open_settings()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        btn_id = event.button.id
        if btn_id == "menu-expense":
            self.action_record("expense")
        elif btn_id == "menu-income":
            self.action_record("income")
        elif btn_id == "menu-transfer":
            self.action_record("transfer")
        elif btn_id == "menu-summary":
            self.action_summary()
        elif btn_id == "menu-transactions":
            self.action_transactions()
        elif btn_id == "menu-budgets":
            self.action_budgets()
        elif btn_id == "menu-bills":
            self.action_bills()
        elif btn_id == "menu-plans":
            self.action_plans()
        elif btn_id == "menu-accounts":
            self.action_accounts()
        elif btn_id == "menu-categories":
            self.action_categories()
        elif btn_id == "menu-export":
            self.action_export()
        elif btn_id == "menu-settings":
            self.action_settings()
        elif btn_id == "menu-quit":
            self.action_exit_app()
