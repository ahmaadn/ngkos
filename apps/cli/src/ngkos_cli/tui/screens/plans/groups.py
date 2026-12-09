"""Plan group form and management screens."""

from __future__ import annotations

from collections.abc import Callable

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, DataTable, Input, Label, Static

from ngkos_cli.cli.render import format_budget_range
from ngkos_cli.domain.models import PlanGroup
from ngkos_cli.exceptions import NgkosError
from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.screens.confirm import ConfirmModal
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.utils.formatting import format_rupiah

__all__ = ("PlanGroupFormScreen", "PlanGroupsScreen")


class PlanGroupFormScreen(Screen[PlanGroup | None]):
    """Form screen to create or update a purchase plan group."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", "Batal", show=False),
        Binding("q", "app.quit", "Keluar", show=False),
    ]

    def __init__(self, service: ServiceNgkos, initial: PlanGroup | None = None) -> None:
        super().__init__()
        self._service = service
        self._initial = initial

    def compose(self) -> ComposeResult:
        initial = self._initial
        yield Static("Ubah Grup Plan" if initial else "Tambah Grup Plan", id="title")
        with VerticalScroll(id="form-scroll"), Vertical(id="form-box"):
            yield Label("Nama grup  (contoh: Setup Kos, Wishlist Gadget)")
            yield Input(value=initial.name if initial else "", id="name")
            yield Label("Deskripsi  (opsional)")
            yield Input(
                value=initial.description if initial else "",
                id="description",
            )
            yield Label("Target bulan  (opsional, format YYYY-MM)")
            yield Input(
                value=(initial.target_month or "") if initial else "",
                id="target-month",
            )
            yield Label("Urutan tampilan  (angka, default 0)")
            yield Input(
                value=str(initial.sort_order) if initial else "0",
                id="sort-order",
            )
            yield Label("", id="error", markup=False)
            with Horizontal(id="buttons"):
                yield LabelButton("Simpan", id="save", classes="primary")
                yield LabelButton("Batal", id="cancel")
        yield Static("tab isian · enter urutan: simpan · esc batal · q keluar", id="hint")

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
        if event.input.id == "sort-order":
            self._save()
        else:
            self.focus_next()

    def _save(self) -> None:
        name_val = self.query_one("#name", Input).value
        desc_val = self.query_one("#description", Input).value
        month_val = self.query_one("#target-month", Input).value
        order_val = self.query_one("#sort-order", Input).value
        try:
            if self._initial is None:
                saved = self._service.add_plan_group(
                    name_val,
                    description=desc_val,
                    target_month=month_val or None,
                    sort_order=order_val,
                )
            else:
                saved = self._service.update_plan_group(
                    self._initial.id,
                    name=name_val,
                    description=desc_val,
                    target_month=month_val,
                    clear_target_month=(not month_val.strip()),
                    sort_order=order_val,
                )
        except NgkosError as err:
            self.query_one("#error", Label).update(str(err))
            return
        self.dismiss(saved)


class PlanGroupsScreen(NgkosBaseScreen):
    """Manage plan groups and inspect group-level budget totals."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "back", "Kembali", show=False),
        Binding("a", "add_group", "Tambah", show=False),
        Binding("e", "edit_group", "Ubah", show=False),
        Binding("x", "archive_group", "Arsip/Aktif", show=False),
        Binding("d", "delete_group", "Hapus", show=False),
    ]

    def __init__(self, on_select_group: Callable[[int], None] | None = None) -> None:
        super().__init__()
        self._on_select_group = on_select_group

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static("Grup Rencana Pembelian", id="title")
            yield Static(id="empty")
            yield DataTable(id="table", cursor_type="row", zebra_stripes=False)
            with Horizontal(id="actions"):
                yield LabelButton("Buka grup", id="open-group", classes="primary")
                yield LabelButton("Tambah grup", id="add-group", classes="primary")
                yield LabelButton("Ubah", id="edit-group")
                yield LabelButton("Arsip/Aktif", id="archive-group")
                yield LabelButton("Hapus", id="delete-group", classes="danger")
                yield LabelButton("Kembali", id="back")
        yield Static(
            "enter buka grup · a tambah · e ubah · x arsip · d hapus · esc kembali · q keluar",
            id="hint",
        )

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns(
            "Grup",
            "Target",
            "Rencana",
            "Dibeli",
            "Batal",
            "Est. Budget",
            "Terbeli",
            "Status",
        )
        self.refresh_view()
        table.focus()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        event.stop()
        self._open_selected_group()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        btn_id = event.button.id
        if btn_id == "open-group":
            self._open_selected_group()
        elif btn_id == "add-group":
            self.action_add_group()
        elif btn_id == "edit-group":
            self.action_edit_group()
        elif btn_id == "archive-group":
            self.action_archive_group()
        elif btn_id == "delete-group":
            self.action_delete_group()
        elif btn_id == "back":
            self.action_back()

    def refresh_view(self) -> None:
        """Reload plan groups summary table."""
        summaries = self.service.list_plan_group_summaries(include_archived=True)
        table = self.query_one(DataTable)
        old_row = table.cursor_row
        table.clear()

        theme = self.active_theme
        success = theme.success or "green"
        warning = theme.warning or "yellow"

        for grp in summaries:
            est_text = (
                "-"
                if grp.planned_count == 0
                else format_budget_range(grp.planned_min_total, grp.planned_max_total)
            )
            spent_text = (
                "-" if grp.actual_spent_total == 0 else format_rupiah(grp.actual_spent_total)
            )
            status_text = Text(
                "Arsip" if grp.is_archived else "Aktif",
                style="dim" if grp.is_archived else success,
            )
            table.add_row(
                Text(grp.group_name),
                Text(grp.target_month or "-", style="dim"),
                Text(
                    str(grp.planned_count),
                    style=warning if grp.planned_count else "dim",
                    justify="right",
                ),
                Text(
                    str(grp.bought_count),
                    style=success if grp.bought_count else "dim",
                    justify="right",
                ),
                Text(str(grp.skipped_count), style="dim", justify="right"),
                Text(est_text, justify="right"),
                Text(
                    spent_text,
                    style=success if grp.actual_spent_total else "dim",
                    justify="right",
                ),
                status_text,
                key=str(grp.group_id),
            )

        empty_widget = self.query_one("#empty", Static)
        empty_widget.display = not summaries
        empty_widget.update(Text("Belum ada grup plan pembelian."))
        for btn_id in ("#open-group", "#edit-group", "#archive-group", "#delete-group"):
            self.query_one(btn_id, Button).disabled = not summaries
        if summaries:
            table.move_cursor(row=min(old_row, len(summaries) - 1))

    def _selected_group_id(self) -> int | None:
        table = self.query_one(DataTable)
        if table.row_count == 0:
            return None
        key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        return None if key is None else int(key)

    def _open_selected_group(self) -> None:
        group_id = self._selected_group_id()
        if group_id is None:
            return
        if self._on_select_group is not None:
            self._on_select_group(group_id)
        self.app.pop_screen()

    def action_add_group(self) -> None:
        def on_saved(saved: PlanGroup | None) -> None:
            if saved is None:
                return
            self.refresh_view()
            self.notify(f"Grup '{saved.name}' ditambahkan.")

        self.app.push_screen(PlanGroupFormScreen(self.service), on_saved)

    def action_edit_group(self) -> None:
        group_id = self._selected_group_id()
        if group_id is None:
            self.notify("Tidak ada grup yang dipilih.", severity="warning")
            return
        group = self.service.resolve_plan_group(
            group_id, include_archived=True, allow_none_fallback=False
        )
        assert group is not None

        def on_saved(saved: PlanGroup | None) -> None:
            if saved is None:
                return
            self.refresh_view()
            self.notify(f"Grup '{saved.name}' diperbarui.")

        self.app.push_screen(PlanGroupFormScreen(self.service, group), on_saved)

    def action_archive_group(self) -> None:
        group_id = self._selected_group_id()
        if group_id is None:
            self.notify("Tidak ada grup yang dipilih.", severity="warning")
            return
        try:
            group = self.service.toggle_plan_group_archive(group_id)
        except NgkosError as err:
            self.notify(str(err), severity="error")
            return
        self.refresh_view()
        label = "diarsipkan" if group.is_archived else "diaktifkan kembali"
        self.notify(f"Grup '{group.name}' {label}.")

    def action_delete_group(self) -> None:
        group_id = self._selected_group_id()
        if group_id is None:
            self.notify("Tidak ada grup yang dipilih.", severity="warning")
            return
        group = self.service.resolve_plan_group(
            group_id, include_archived=True, allow_none_fallback=False
        )
        assert group is not None

        def on_confirmed(accepted: bool | None) -> None:
            if not accepted:
                return
            try:
                deleted = self.service.delete_plan_group(group.id)
            except NgkosError as err:
                self.notify(str(err), severity="error")
                return
            self.refresh_view()
            self.notify(f"Grup '{deleted.name}' dihapus.")

        self.app.push_screen(
            ConfirmModal(
                f"Hapus grup '{group.name}'?\n\nPlan di dalamnya tetap disimpan tanpa grup."
            ),
            on_confirmed,
        )
