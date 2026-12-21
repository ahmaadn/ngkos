"""Detail screen for a parent expense transaction and its child detail items."""

from __future__ import annotations

from collections.abc import Callable

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Static

from ngkos_cli.cli.render import render_transaction_detail
from ngkos_cli.exceptions import NgkosError, TransactionNotFoundError
from ngkos_cli.tui import messages
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.screens.confirm import ConfirmModal
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.utils.formatting import format_rupiah, format_signed_rupiah

__all__ = ("TransactionDetailScreen",)


class TransactionDetailScreen(NgkosBaseScreen):
    """Displays a parent expense summary card and CRUD table for its detail items."""

    CSS = """
    TransactionDetailScreen #tx-detail {
        height: auto;
        margin-bottom: 1;
        padding: 1 2;
        background: $surface;
        border: round $surface-lighten-1;
    }
    """

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "back", "Kembali", show=False),
        Binding("a", "add_detail", "Tambah detail", show=False),
        Binding("s", "fill_remainder", "Isi sisa", show=False),
        Binding("e", "edit_detail", "Ubah detail", show=False),
        Binding("enter", "edit_detail", "Ubah detail", show=False),
        Binding("d", "delete_detail", "Hapus detail", show=False),
        Binding("u", "edit_parent", "Ubah induk", show=False),
        Binding("x", "delete_parent", "Hapus induk", show=False),
    ]

    def __init__(
        self,
        transaction_id: int,
        *,
        on_changed: Callable[[], None] | None = None,
    ) -> None:
        super().__init__()
        self._transaction_id = transaction_id
        self._on_changed = on_changed
        self._is_deleted = False

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static(messages.TX_DETAIL_TITLE, id="title")
            yield Static(id="tx-detail")
            yield Static(id="empty")
            yield DataTable(id="table", cursor_type="row", zebra_stripes=False)
            with Horizontal(id="actions"):
                yield LabelButton(messages.TX_DETAIL_ADD_BUTTON, id="add-detail", classes="primary")
                yield LabelButton(messages.TX_DETAIL_FILL_BUTTON, id="fill-remainder")
                yield LabelButton(messages.TX_DETAIL_EDIT_BUTTON, id="edit-detail")
                yield LabelButton(
                    messages.TX_DETAIL_DELETE_BUTTON, id="delete-detail", classes="danger"
                )
                yield LabelButton(messages.TX_DETAIL_EDIT_PARENT_BUTTON, id="edit-parent")
                yield LabelButton(
                    messages.TX_DETAIL_DELETE_PARENT_BUTTON, id="delete-parent", classes="danger"
                )
                yield LabelButton(messages.ACTION_BACK, id="back")
        yield Static(messages.TX_DETAIL_HINT, id="hint")

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns("Kategori", "Nominal", "Catatan")
        self.refresh_view()
        table.focus()

    def on_screen_resume(self) -> None:
        if self._is_deleted:
            return
        self.refresh_view()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        event.stop()
        self.action_edit_detail()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        btn_id = event.button.id
        if btn_id == "add-detail":
            self.action_add_detail()
        elif btn_id == "fill-remainder":
            self.action_fill_remainder()
        elif btn_id == "edit-detail":
            self.action_edit_detail()
        elif btn_id == "delete-detail":
            self.action_delete_detail()
        elif btn_id == "edit-parent":
            self.action_edit_parent()
        elif btn_id == "delete-parent":
            self.action_delete_parent()
        elif btn_id == "back":
            self.action_back()

    def _notify_parent_changed(self) -> None:
        if self._on_changed is not None:
            self._on_changed()

    def refresh_view(self) -> None:
        """Reload parent expense summary and its child detail rows."""
        try:
            parent = self.service.get_transaction(self._transaction_id)
            children = self.service.list_transaction_children(self._transaction_id)
        except (TransactionNotFoundError, NgkosError):
            if not self._is_deleted:
                self._is_deleted = True
                self.app.pop_screen()
            return

        theme = self.active_theme
        success = theme.success or "green"
        warning = theme.warning or "yellow"
        error = theme.error or "red"
        muted = theme.variables.get("text-muted", "dim")

        self.query_one("#title", Static).update(f"{messages.TX_DETAIL_TITLE} #{parent.id}")
        self.query_one("#tx-detail", Static).update(
            render_transaction_detail(
                parent,
                success_color=success,
                warning_color=warning,
                error_color=error,
                muted_color=muted,
            )
        )

        table = self.query_one(DataTable)
        old_row = table.cursor_row
        table.clear()

        for child in children:
            table.add_row(
                Text(child.category_name or "-"),
                Text(
                    format_signed_rupiah(child.amount, child.type),
                    style=error,
                    justify="right",
                ),
                Text(child.note, style="dim"),
                key=str(child.id),
            )

        empty_widget = self.query_one("#empty", Static)
        empty_widget.display = not children
        empty_widget.update(Text(messages.TX_DETAIL_EMPTY))

        self.query_one("#fill-remainder", Button).disabled = parent.unallocated_amount <= 0
        self.query_one("#edit-detail", Button).disabled = not children
        self.query_one("#delete-detail", Button).disabled = not children
        if children:
            table.move_cursor(row=min(old_row, len(children) - 1))

    def _selected_child_id(self) -> int | None:
        table = self.query_one(DataTable)
        if table.row_count == 0:
            return None
        key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        return None if key is None else int(key)

    def _on_data_saved(self) -> None:
        self.refresh_view()
        self._notify_parent_changed()

    def action_add_detail(self) -> None:
        parent = self.service.get_transaction(self._transaction_id)
        self.ngkos.open_transaction_form("expense", parent=parent, on_saved=self._on_data_saved)

    def action_fill_remainder(self) -> None:
        parent = self.service.get_transaction(self._transaction_id)
        if parent.unallocated_amount <= 0:
            self.notify("Tidak ada sisa nominal yang belum dirinci.", severity="warning")
            return
        self.ngkos.open_transaction_form(
            "expense",
            parent=parent,
            prefill_amount=parent.unallocated_amount,
            on_saved=self._on_data_saved,
        )

    def action_edit_detail(self) -> None:
        child_id = self._selected_child_id()
        if child_id is None:
            self.notify("Tidak ada detail yang dipilih.", severity="warning")
            return
        parent = self.service.get_transaction(self._transaction_id)
        child = self.service.get_transaction(child_id)
        self.ngkos.open_transaction_form(
            "expense",
            initial=child,
            parent=parent,
            on_saved=self._on_data_saved,
        )

    def action_delete_detail(self) -> None:
        child_id = self._selected_child_id()
        if child_id is None:
            self.notify("Tidak ada detail yang dipilih.", severity="warning")
            return
        child = self.service.get_transaction(child_id)
        detail = f'{child.category_name or "-"} · {format_rupiah(child.amount)}\n"{child.note}"'

        def on_confirmed(accepted: bool | None) -> None:
            if not accepted:
                return
            try:
                self.service.delete_transaction(child_id)
            except NgkosError as err:
                self.notify(str(err), severity="error")
                return
            self._on_data_saved()
            self.notify(messages.NOTIFY_DETAIL_DELETED)

        self.app.push_screen(
            ConfirmModal(messages.TX_DETAIL_DELETE_CONFIRM.format(detail=detail)),
            on_confirmed,
        )

    def action_edit_parent(self) -> None:
        parent = self.service.get_transaction(self._transaction_id)
        self.ngkos.open_transaction_form(
            parent.type,
            initial=parent,
            on_saved=self._on_data_saved,
        )

    def action_delete_parent(self) -> None:
        parent = self.service.get_transaction(self._transaction_id)
        detail = (
            f"{parent.transaction_date.isoformat()} · {parent.category_name or '-'} · "
            f'{format_rupiah(parent.amount)}\n"{parent.note}"'
        )
        if parent.has_details:
            warning = messages.TX_PARENT_DELETE_WARNING.format(count=parent.detail_count)
            prompt = f"Hapus transaksi induk ini?\n\n{detail}\n\n{warning}"
        else:
            prompt = f"Hapus transaksi induk ini?\n\n{detail}"

        def on_confirmed(accepted: bool | None) -> None:
            if not accepted:
                return
            try:
                self.service.delete_transaction(self._transaction_id)
            except NgkosError as err:
                self.notify(str(err), severity="error")
                return
            self._is_deleted = True
            self._notify_parent_changed()
            self.app.pop_screen()
            self.notify(messages.NOTIFY_TX_DELETED)

        self.app.push_screen(ConfirmModal(prompt), on_confirmed)
