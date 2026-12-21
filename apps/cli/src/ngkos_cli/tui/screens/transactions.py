"""Transactions table screen with month navigation, search, create, edit, and delete."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Input, Static

from ngkos_cli.cli.render import build_transaction_cells
from ngkos_cli.config import TransactionType
from ngkos_cli.exceptions import NgkosError
from ngkos_cli.tui import messages
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.screens.confirm import ConfirmModal
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.tui.widgets.month_nav import MonthNav
from ngkos_cli.utils.dates import end_of_month, month_name, shift_month, start_of_month
from ngkos_cli.utils.formatting import format_rupiah


class TransactionsScreen(NgkosBaseScreen):
    """Monthly transaction browser with search and CRUD actions."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "escape_or_back", "Kembali", show=False),
        Binding("enter", "open_detail", "Detail", show=False),
        Binding("a", "add_tx('expense')", "Pengeluaran", show=False),
        Binding("i", "add_tx('income')", "Pemasukan", show=False),
        Binding("f", "add_tx('transfer')", "Transfer", show=False),
        Binding("e", "edit_tx", "Ubah", show=False),
        Binding("d", "delete_tx", "Hapus", show=False),
        Binding("b", "shift_month(-1)", "Bulan lalu", show=False),
        Binding("n", "shift_month(1)", "Bulan depan", show=False),
        Binding("t", "current_month", "Bulan ini", show=False),
        Binding("slash", "focus_search", "Cari", show=False),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static("Transaksi", id="title")
            yield MonthNav()
            yield Input(
                placeholder="Cari catatan / kategori / akun... (/ untuk cari)",
                id="search-bar",
            )
            yield Static(id="empty")
            yield DataTable(id="table", cursor_type="row", zebra_stripes=False)
            with Horizontal(id="actions"):
                yield LabelButton("Pengeluaran", id="add-expense", classes="primary")
                yield LabelButton("Pemasukan", id="add-income")
                yield LabelButton("Transfer", id="add-transfer")
                yield LabelButton("Ubah", id="edit-tx")
                yield LabelButton("Hapus", id="delete-tx", classes="danger")
                yield LabelButton("Kembali", id="back")
        yield Static(messages.TX_LIST_HINT, id="hint")

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns("Tanggal", "Akun", "Kategori", "Nominal", "Catatan")
        self.refresh_view()
        table.focus()

    def on_screen_resume(self) -> None:
        self.refresh_view()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "search-bar":
            self.refresh_view()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "search-bar":
            event.stop()
            self.query_one(DataTable).focus()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        event.stop()
        self.action_open_detail()

    def on_month_nav_month_changed(self, event: MonthNav.MonthChanged) -> None:
        event.stop()
        if event.offset is None:
            self.action_current_month()
        else:
            self.action_shift_month(event.offset)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        btn_id = event.button.id
        if btn_id == "add-expense":
            self.action_add_tx("expense")
        elif btn_id == "add-income":
            self.action_add_tx("income")
        elif btn_id == "add-transfer":
            self.action_add_tx("transfer")
        elif btn_id == "edit-tx":
            self.action_edit_tx()
        elif btn_id == "delete-tx":
            self.action_delete_tx()
        elif btn_id == "back":
            self.action_back()

    def refresh_view(self) -> None:
        """Reload monthly top-level transactions filtered by search text (including children)."""
        month = self.ngkos.active_month
        query = self.query_one("#search-bar", Input).value.strip()
        first_day = start_of_month(month)
        items = self.service.list_transactions(
            date_from=first_day,
            date_to=end_of_month(first_day),
            search=query or None,
        )

        table = self.query_one(DataTable)
        old_row = table.cursor_row
        table.clear()
        self.query_one(MonthNav).set_month(month)

        theme = self.active_theme
        income_style = theme.success or "green"
        expense_style = theme.error or "red"
        transfer_style = theme.primary or "cyan"

        for tx in items:
            cells = build_transaction_cells(
                tx,
                income_style=income_style,
                expense_style=expense_style,
                transfer_style=transfer_style,
            )
            table.add_row(*cells, key=str(tx.id))

        empty_widget = self.query_one("#empty", Static)
        empty_widget.display = not items
        if query:
            empty_widget.update(Text(f"Tidak ada transaksi yang cocok dengan '{query}'."))
        else:
            empty_widget.update(Text(f"Belum ada transaksi di {month_name(month)}."))

        self.query_one("#edit-tx", Button).disabled = not items
        self.query_one("#delete-tx", Button).disabled = not items
        if items:
            table.move_cursor(row=min(old_row, len(items) - 1))

    def _selected_tx_id(self) -> int | None:
        table = self.query_one(DataTable)
        if table.row_count == 0:
            return None
        row_key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        return None if row_key is None else int(row_key)

    def action_focus_search(self) -> None:
        self.query_one("#search-bar", Input).focus()

    def action_escape_or_back(self) -> None:
        search_input = self.query_one("#search-bar", Input)
        if search_input.has_focus:
            if search_input.value:
                search_input.value = ""
            self.query_one(DataTable).focus()
            return
        self.action_back()

    def action_shift_month(self, offset: int) -> None:
        self.ngkos.active_month = shift_month(self.ngkos.active_month, offset)
        self.refresh_view()

    def action_current_month(self) -> None:
        self.ngkos.active_month = start_of_month(self.service.today())
        self.refresh_view()

    def action_add_tx(self, tx_type: TransactionType) -> None:
        self.ngkos.open_transaction_form(tx_type, on_saved=self.refresh_view)

    def action_open_detail(self) -> None:
        tx_id = self._selected_tx_id()
        if tx_id is None:
            self.notify("Tidak ada transaksi yang dipilih.", severity="warning")
            return
        tx = self.service.get_transaction(tx_id)
        if tx.type == "expense":
            self.ngkos.open_transaction_detail(tx.id, on_changed=self.refresh_view)
        else:
            self.ngkos.open_transaction_form(tx.type, initial=tx, on_saved=self.refresh_view)

    def action_edit_tx(self) -> None:
        tx_id = self._selected_tx_id()
        if tx_id is None:
            self.notify("Tidak ada transaksi yang dipilih.", severity="warning")
            return
        tx = self.service.get_transaction(tx_id)
        self.ngkos.open_transaction_form(tx.type, initial=tx, on_saved=self.refresh_view)

    def action_delete_tx(self) -> None:
        tx_id = self._selected_tx_id()
        if tx_id is None:
            self.notify("Tidak ada transaksi yang dipilih.", severity="warning")
            return
        tx = self.service.get_transaction(tx_id)
        cat_label = tx.category_name or "Transfer"
        detail = (
            f"{tx.transaction_date.isoformat()} · {cat_label} · "
            f'{format_rupiah(tx.amount)}\n"{tx.note}"'
        )
        if tx.has_details:
            warning = messages.TX_PARENT_DELETE_WARNING.format(count=tx.detail_count)
            prompt = f"Hapus transaksi ini?\n\n{detail}\n\n{warning}"
        else:
            prompt = f"Hapus transaksi ini?\n\n{detail}"

        def on_confirmed(accepted: bool | None) -> None:
            if not accepted:
                return
            try:
                self.service.delete_transaction(tx_id)
            except NgkosError as err:
                self.notify(str(err), severity="error")
                return
            self.refresh_view()
            self.notify(messages.NOTIFY_TX_DELETED)

        self.app.push_screen(
            ConfirmModal(prompt),
            on_confirmed,
        )
