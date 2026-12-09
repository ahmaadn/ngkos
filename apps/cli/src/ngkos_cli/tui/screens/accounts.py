"""Account management screens."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, DataTable, Input, Label, Select, Static

from ngkos_cli.utils.formatting import format_rupiah
from ngkos_cli.cli.render import ACCOUNT_TYPE_LABELS
from ngkos_cli.tui.widgets import LabelButton
from ngkos_cli.config import AccountType
from ngkos_cli.exceptions import NgkosError
from ngkos_cli.domain.models import Account
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.services.transactions import ServiceNgkos


class AccountFormScreen(Screen[Account | None]):
    """Form screen to create a new financial account."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", "Batal", show=False),
        Binding("q", "app.quit", "Keluar", show=False),
    ]

    def __init__(self, service: ServiceNgkos) -> None:
        super().__init__()
        self._service = service

    def compose(self) -> ComposeResult:
        type_options: list[tuple[str, AccountType]] = [
            ("Tunai (cash)", "cash"),
            ("Bank (bank)", "bank"),
            ("E-Wallet (ewallet)", "ewallet"),
        ]
        yield Static("Tambah Akun", id="title")
        with VerticalScroll(id="form-scroll"):
            with Vertical(id="form-box"):
                yield Label("Nama akun  (contoh: BCA, GoPay)")
                yield Input(id="name")
                yield Label("Tipe akun")
                yield Select(
                    type_options,
                    value="bank",
                    allow_blank=False,
                    id="account-type",
                )
                yield Label("Saldo awal  (0 · 500rb · 1jt)")
                yield Input(value="0", id="initial-balance")
                yield Label("", id="error", markup=False)
                with Horizontal(id="buttons"):
                    yield LabelButton("Simpan", id="save")
                    yield LabelButton("Batal", id="cancel")
        yield Static("tab isian · enter saldo: simpan · esc batal · q keluar", id="hint")

    def on_mount(self) -> None:
        self.query_one("#name", Input).focus()

    def action_cancel(self) -> None:
        self.dismiss(None)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "save":
            self._save()
        else:
            self.dismiss(None)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        if event.input.id == "initial-balance":
            self._save()
        else:
            self.focus_next()

    def _save(self) -> None:
        acc_type = self.query_one("#account-type", Select).value
        if acc_type == Select.NULL:
            self.query_one("#error", Label).update("Pilih tipe akun.")
            return
        try:
            saved = self._service.add_account(
                name=self.query_one("#name", Input).value,
                account_type=str(acc_type),  # type: ignore[arg-type]
                initial_balance=self.query_one("#initial-balance", Input).value,
            )
        except NgkosError as err:
            self.query_one("#error", Label).update(str(err))
            return
        self.dismiss(saved)


class AccountsScreen(NgkosBaseScreen):
    """Display accounts, live balances, and allow adding/toggling accounts."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "back", "Kembali", show=False),
        Binding("a", "add_account", "Tambah", show=False),
        Binding("x", "toggle_account", "Aktif/Nonaktif", show=False),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static("Daftar Akun", id="title")
            yield Static(id="subtitle")
            yield Static(id="empty")
            yield DataTable(id="table", cursor_type="row", zebra_stripes=False)
            with Horizontal(id="actions"):
                yield LabelButton("Tambah akun", id="add-account")
                yield LabelButton("Aktif/Nonaktif", id="toggle-account")
                yield LabelButton("Kembali", id="back")
        yield Static("a tambah · x aktif/nonaktif · esc kembali · q keluar", id="hint")

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns("Nama", "Tipe", "Saldo Awal", "Saldo Saat Ini", "Status")
        self.refresh_view()
        table.focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        btn_id = event.button.id
        if btn_id == "add-account":
            self.action_add_account()
        elif btn_id == "toggle-account":
            self.action_toggle_account()
        elif btn_id == "back":
            self.action_back()

    def refresh_view(self) -> None:
        """Reload all accounts and current balances."""
        accounts = self.service.list_accounts(include_inactive=True)
        total_active = sum(a.current_balance for a in accounts if a.is_active)

        theme = self.active_theme
        success = theme.success or "green"
        error = theme.error or "red"

        subtitle = Text("Total saldo akun aktif: ")
        subtitle.append(
            format_rupiah(total_active),
            style=f"bold {success if total_active >= 0 else error}",
        )
        self.query_one("#subtitle", Static).update(subtitle)

        table = self.query_one(DataTable)
        old_row = table.cursor_row
        table.clear()

        for acc in accounts:
            bal_style = success if acc.current_balance >= 0 else error
            status_text = Text(
                "Aktif" if acc.is_active else "Nonaktif",
                style=success if acc.is_active else "dim",
            )
            table.add_row(
                Text(acc.name),
                Text(ACCOUNT_TYPE_LABELS.get(acc.type) or acc.type, style="dim"),
                Text(format_rupiah(acc.initial_balance), justify="right", style="dim"),
                Text(
                    format_rupiah(acc.current_balance),
                    style=f"bold {bal_style}",
                    justify="right",
                ),
                status_text,
                key=str(acc.id),
            )

        empty_widget = self.query_one("#empty", Static)
        empty_widget.display = not accounts
        empty_widget.update(Text("Belum ada akun."))
        self.query_one("#toggle-account", Button).disabled = not accounts
        if accounts:
            table.move_cursor(row=min(old_row, len(accounts) - 1))

    def _selected_account_id(self) -> int | None:
        table = self.query_one(DataTable)
        if table.row_count == 0:
            return None
        key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        return None if key is None else int(key)

    def action_add_account(self) -> None:
        def on_saved(saved: Account | None) -> None:
            if saved is None:
                return
            self.refresh_view()
            self.notify(f"Akun '{saved.name}' ditambahkan.")

        self.app.push_screen(AccountFormScreen(self.service), on_saved)

    def action_toggle_account(self) -> None:
        acc_id = self._selected_account_id()
        if acc_id is None:
            self.notify("Tidak ada akun yang dipilih.", severity="warning")
            return
        try:
            acc = self.service.toggle_account(acc_id)
        except NgkosError as err:
            self.notify(str(err), severity="error")
            return
        self.refresh_view()
        label = "aktif" if acc.is_active else "nonaktif"
        self.notify(f"Akun '{acc.name}' sekarang {label}.")
