"""Detail screen for a single purchase plan and its links."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Static

from ngkos_cli.cli.render import render_plan_detail
from ngkos_cli.domain.models import Plan, PlanLink
from ngkos_cli.exceptions import NgkosError
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.screens.confirm import ConfirmModal
from ngkos_cli.tui.screens.plans.forms import (
    PlanBuyScreen,
    PlanFormScreen,
    PlanLinkFormScreen,
)
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.utils.formatting import format_rupiah

__all__ = ("PlanDetailScreen",)


class PlanDetailScreen(NgkosBaseScreen):
    """Detail view for a purchase plan and its purchase links."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "back", "Kembali", show=False),
        Binding("a", "add_link", "Tambah link", show=False),
        Binding("p", "make_primary", "Link utama", show=False),
        Binding("d", "delete_link", "Hapus link", show=False),
        Binding("b", "buy_plan", "Beli", show=False),
        Binding("x", "skip_plan", "Batal beli", show=False),
        Binding("r", "reopen_plan", "Rencanakan", show=False),
        Binding("e", "edit_plan", "Ubah plan", show=False),
    ]

    def __init__(self, plan_id: int) -> None:
        super().__init__()
        self._plan_id = plan_id

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static("Detail Rencana Pembelian", id="title")
            yield Static(id="plan-detail")
            yield Static(id="empty")
            yield DataTable(id="table", cursor_type="row", zebra_stripes=False)
            with Horizontal(id="actions"):
                yield LabelButton("Tambah link", id="add-link", classes="primary")
                yield LabelButton("Link utama", id="primary-link")
                yield LabelButton("Hapus link", id="delete-link", classes="danger")
                yield LabelButton("Beli", id="buy-plan", classes="primary")
                yield LabelButton("Batal beli", id="skip-plan")
                yield LabelButton("Rencanakan", id="reopen-plan")
                yield LabelButton("Ubah plan", id="edit-plan")
                yield LabelButton("Kembali", id="back")
        yield Static(
            "a tambah link · p utama · d hapus link · b beli · "
            "x batal · r rencanakan · e ubah · esc kembali",
            id="hint",
        )

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns("Utama", "Label", "Harga", "URL")
        self.refresh_view()
        table.focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        btn_id = event.button.id
        if btn_id == "add-link":
            self.action_add_link()
        elif btn_id == "primary-link":
            self.action_make_primary()
        elif btn_id == "delete-link":
            self.action_delete_link()
        elif btn_id == "buy-plan":
            self.action_buy_plan()
        elif btn_id == "skip-plan":
            self.action_skip_plan()
        elif btn_id == "reopen-plan":
            self.action_reopen_plan()
        elif btn_id == "edit-plan":
            self.action_edit_plan()
        elif btn_id == "back":
            self.action_back()

    def refresh_view(self) -> None:
        """Reload plan details and links table."""
        plan = self.service.get_plan(self._plan_id)
        links = self.service.list_plan_links(self._plan_id)

        theme = self.active_theme
        success = theme.success or "green"
        warning = theme.warning or "yellow"
        error = theme.error or "red"
        accent = theme.accent or "cyan"

        self.query_one("#plan-detail", Static).update(
            render_plan_detail(
                plan,
                success_color=success,
                warning_color=warning,
                error_color=error,
            )
        )

        table = self.query_one(DataTable)
        old_row = table.cursor_row
        table.clear()

        for link in links:
            price_str = "-" if link.listed_price is None else format_rupiah(link.listed_price)
            table.add_row(
                Text("*" if link.is_primary else "", style=f"bold {accent}"),
                Text(link.title or "-", style="" if link.title else "dim"),
                Text(price_str, justify="right"),
                Text(link.url),
                key=str(link.id),
            )

        empty_widget = self.query_one("#empty", Static)
        empty_widget.display = not links
        empty_widget.update(Text("Belum ada link pembelian untuk item ini."))
        self.query_one("#primary-link", Button).disabled = not links
        self.query_one("#delete-link", Button).disabled = not links
        if links:
            table.move_cursor(row=min(old_row, len(links) - 1))

    def _selected_link_id(self) -> int | None:
        table = self.query_one(DataTable)
        if table.row_count == 0:
            return None
        key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        return None if key is None else int(key)

    def action_add_link(self) -> None:
        def on_saved(saved: PlanLink | None) -> None:
            if saved is None:
                return
            self.refresh_view()
            self.notify("Link pembelian ditambahkan.")

        self.app.push_screen(PlanLinkFormScreen(self.service, self._plan_id), on_saved)

    def action_make_primary(self) -> None:
        link_id = self._selected_link_id()
        if link_id is None:
            self.notify("Tidak ada link yang dipilih.", severity="warning")
            return
        try:
            self.service.set_primary_plan_link(link_id)
        except NgkosError as err:
            self.notify(str(err), severity="error")
            return
        self.refresh_view()
        self.notify("Link utama diperbarui.")

    def action_delete_link(self) -> None:
        link_id = self._selected_link_id()
        if link_id is None:
            self.notify("Tidak ada link yang dipilih.", severity="warning")
            return

        def on_confirmed(accepted: bool | None) -> None:
            if not accepted:
                return
            try:
                self.service.delete_plan_link(link_id)
            except NgkosError as err:
                self.notify(str(err), severity="error")
                return
            self.refresh_view()
            self.notify("Link pembelian dihapus.")

        self.app.push_screen(ConfirmModal("Hapus link pembelian yang dipilih?"), on_confirmed)

    def action_buy_plan(self) -> None:
        plan = self.service.get_plan(self._plan_id)

        def on_bought(saved: Plan | None) -> None:
            if saved is None:
                return
            self.refresh_view()
            self.notify(f"Plan '{saved.name}' ditandai dibeli.")

        self.app.push_screen(PlanBuyScreen(self.service, plan), on_bought)

    def action_skip_plan(self) -> None:
        try:
            saved = self.service.mark_plan_skipped(self._plan_id)
        except NgkosError as err:
            self.notify(str(err), severity="error")
            return
        self.refresh_view()
        self.notify(f"Plan '{saved.name}' ditandai batal.")

    def action_reopen_plan(self) -> None:
        try:
            saved = self.service.reopen_plan(self._plan_id)
        except NgkosError as err:
            self.notify(str(err), severity="error")
            return
        self.refresh_view()
        self.notify(f"Plan '{saved.name}' kembali ke status rencana.")

    def action_edit_plan(self) -> None:
        plan = self.service.get_plan(self._plan_id)

        def on_saved(saved: Plan | None) -> None:
            if saved is None:
                return
            self.refresh_view()
            self.notify(f"Plan '{saved.name}' diperbarui.")

        self.app.push_screen(PlanFormScreen(self.service, initial=plan), on_saved)
