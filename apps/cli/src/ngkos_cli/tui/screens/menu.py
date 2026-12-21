"""Main dashboard menu screen with grouped navigation and live monthly overview."""

from __future__ import annotations

from rich.console import Group
from rich.table import Table
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.events import Resize
from textual.widgets import Button, Static

from ngkos_cli.config import TransactionType
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.widgets.expense_sparkline import ExpenseSparkline
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.utils.dates import month_name
from ngkos_cli.utils.formatting import format_rupiah, format_signed_rupiah


class MenuScreen(NgkosBaseScreen):
    """Main vertical navigation menu screen with live financial overview."""

    CSS = """
    MenuScreen #title {
        margin-bottom: 0;
        color: $accent;
    }
    MenuScreen #menu-layout {
        height: 1fr;
    }
    MenuScreen #menu {
        width: 36;
        max-width: 100%;
        height: 1fr;
        padding: 1 2;
        background: $surface;
        border: round $surface-lighten-1;
        overflow-y: auto;
    }
    MenuScreen .menu-section {
        color: $text-muted;
        text-style: bold;
        height: auto;
        margin-top: 1;
        margin-bottom: 0;
    }
    MenuScreen .menu-section.first {
        margin-top: 0;
    }
    MenuScreen LabelButton.menu {
        width: 100%;
    }
    MenuScreen #overview-panel {
        width: 1fr;
        height: 1fr;
        margin-left: 2;
        overflow-y: auto;
    }
    MenuScreen #overview-accounts, MenuScreen #overview-status {
        height: auto;
    }
    MenuScreen #overview-sparkline {
        margin-top: 1;
    }
    """

    BINDINGS = [  # noqa: RUF012
        Binding("a", "record('expense')", "Pengeluaran", show=False),
        Binding("i", "record('income')", "Pemasukan", show=False),
        Binding("f", "record('transfer')", "Transfer", show=False),
        Binding("r", "summary", "Ringkasan", show=False),
        Binding("t", "transactions", "Transaksi", show=False),
        Binding("v", "tracks", "Track", show=False),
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
        with Horizontal(id="menu-layout"):
            with Vertical(id="menu"):
                yield Static("CATAT", classes="menu-section first")
                yield LabelButton(
                    r"\[a] Catat pengeluaran", id="menu-expense", classes="menu primary"
                )
                yield LabelButton(r"\[i] Catat pemasukan", id="menu-income", classes="menu")
                yield LabelButton(r"\[f] Catat transfer", id="menu-transfer", classes="menu")

                yield Static("PANTAU", classes="menu-section")
                yield LabelButton(r"\[r] Ringkasan & saldo", id="menu-summary", classes="menu")
                yield LabelButton(r"\[t] Transaksi", id="menu-transactions", classes="menu")
                yield LabelButton(r"\[v] Track transaksi", id="menu-tracks", classes="menu")

                yield Static("KELOLA", classes="menu-section")
                yield LabelButton(r"\[b] Anggaran bulanan", id="menu-budgets", classes="menu")
                yield LabelButton(r"\[g] Tagihan rutin", id="menu-bills", classes="menu")
                yield LabelButton(r"\[p] Rencana pembelian", id="menu-plans", classes="menu")
                yield LabelButton(r"\[k] Akun", id="menu-accounts", classes="menu")
                yield LabelButton(r"\[c] Kategori", id="menu-categories", classes="menu")

                yield Static("SISTEM", classes="menu-section")
                yield LabelButton(r"\[x] Ekspor data", id="menu-export", classes="menu")
                yield LabelButton(r"\[s] Pengaturan", id="menu-settings", classes="menu")
                yield LabelButton(r"\[q] Keluar", id="menu-quit", classes="menu danger")

            with VerticalScroll(id="overview-panel"):
                with Vertical(classes="card"):
                    yield Static("Ringkasan Bulan Ini", classes="section-title")
                    yield Static(id="overview-cashflow")
                    yield ExpenseSparkline(compact=True, id="overview-sparkline")
                with Vertical(classes="card"):
                    yield Static("Saldo Akun", classes="section-title")
                    yield Static(id="overview-accounts")
                with Vertical(classes="card"):
                    yield Static("Tagihan & Rencana", classes="section-title")
                    yield Static(id="overview-status")

        yield Static("↑↓ pilih · enter buka · huruf pintas · q keluar", id="hint")

    def on_mount(self) -> None:
        self.refresh_view()
        self.query_one("#menu-expense", LabelButton).focus()

    def on_resize(self, event: Resize) -> None:
        self.query_one("#overview-panel").display = event.size.width >= 80

    def on_screen_resume(self) -> None:
        self.refresh_view()

    def refresh_view(self) -> None:
        """Refresh active month, live total balance, and overview cards."""
        month = self.ngkos.active_month
        summary = self.service.get_monthly_summary(month)
        total_balance = self.service.get_total_balance()
        theme = self.active_theme
        success = theme.success or "green"
        error = theme.error or "red"
        warning = theme.warning or "yellow"
        muted = theme.variables.get("text-muted", "dim")

        balance_color = success if total_balance >= 0 else error
        subtitle = Text(f"{month_name(month)} · total saldo ")
        subtitle.append(format_rupiah(total_balance), style=f"bold {balance_color}")
        self.query_one("#subtitle", Static).update(subtitle)

        cashflow = Table.grid(padding=(0, 3))
        cashflow.add_column()
        cashflow.add_column(justify="right")
        cashflow.add_row("Saldo awal bulan", format_rupiah(summary.opening_balance))
        cashflow.add_row(
            Text("Pemasukan", style=success),
            Text(format_rupiah(summary.total_income), style=success),
        )
        cashflow.add_row(
            Text("Pengeluaran", style=error),
            Text(format_rupiah(summary.total_expense), style=error),
        )
        net_style = success if summary.net_cashflow >= 0 else error
        cashflow.add_row(
            "Arus kas bersih",
            Text(
                format_signed_rupiah(
                    abs(summary.net_cashflow),
                    "income" if summary.net_cashflow >= 0 else "expense",
                ),
                style=net_style,
            ),
        )
        closing_style = success if summary.closing_balance >= 0 else error
        cashflow.add_row(
            Text("Saldo akhir", style="bold"),
            Text(format_rupiah(summary.closing_balance), style=f"bold {closing_style}"),
        )
        self.query_one("#overview-cashflow", Static).update(cashflow)
        month_transactions = self.service.list_month_transactions(month)
        self.query_one("#overview-sparkline", ExpenseSparkline).update_from_transactions(
            month, month_transactions
        )

        if summary.account_balances:
            acc_grid = Table.grid(padding=(0, 3))
            acc_grid.add_column()
            acc_grid.add_column(justify="right")
            for item in summary.account_balances[:5]:
                bal_style = success if item.current_balance >= 0 else error
                acc_grid.add_row(
                    item.name, Text(format_rupiah(item.current_balance), style=bal_style)
                )
            if len(summary.account_balances) > 5:
                acc_grid.add_row(
                    Text(f"+{len(summary.account_balances) - 5} akun lainnya", style=muted),
                    Text(""),
                )
            self.query_one("#overview-accounts", Static).update(acc_grid)
        else:
            self.query_one("#overview-accounts", Static).update(
                Text("Belum ada akun aktif. Tekan [k] untuk menambah.", style=muted)
            )

        bill_statuses = self.service.list_recurring_bills(month, include_inactive=False)
        unpaid_count = sum(1 for item in bill_statuses if not item.is_paid)
        planned_items = self.service.list_plans(status="planned", include_archived_groups=False)

        status_lines: list[Text] = []
        if not bill_statuses:
            status_lines.append(Text("Tagihan rutin: belum ada", style=muted))
        elif unpaid_count > 0:
            line = Text("Tagihan belum dibayar: ")
            line.append(f"{unpaid_count}", style=f"bold {warning}")
            status_lines.append(line)
        else:
            status_lines.append(Text("Tagihan bulan ini: semua lunas", style=success))

        plan_line = Text("Rencana pembelian aktif: ")
        plan_line.append(str(len(planned_items)), style="bold" if planned_items else muted)
        status_lines.append(plan_line)
        self.query_one("#overview-status", Static).update(Group(*status_lines))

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

    def action_tracks(self) -> None:
        self.ngkos.open_tracks()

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
        elif btn_id == "menu-tracks":
            self.action_tracks()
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
