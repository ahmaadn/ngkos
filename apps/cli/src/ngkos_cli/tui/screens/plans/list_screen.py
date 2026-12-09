"""Main grouped purchase plans browser screen."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Input, Static

from ngkos_cli.cli.render import (
    PLAN_PRIORITY_LABELS,
    PLAN_STATUS_LABELS,
    format_budget_range,
)
from ngkos_cli.config import PlanStatus
from ngkos_cli.domain.models import Plan
from ngkos_cli.exceptions import NgkosError
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.screens.confirm import ConfirmModal
from ngkos_cli.tui.screens.plans.detail import PlanDetailScreen
from ngkos_cli.tui.screens.plans.forms import PlanBuyScreen, PlanFormScreen
from ngkos_cli.tui.screens.plans.groups import PlanGroupsScreen
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.utils.formatting import format_rupiah

__all__ = ("PlansScreen",)


class PlansScreen(NgkosBaseScreen):
    """Main grouped purchase plans browser with status, group, and search filters."""

    _STATUS_CYCLE: tuple[PlanStatus | None, ...] = (
        "planned",
        None,
        "bought",
        "skipped",
    )

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "escape_or_back", "Kembali", show=False),
        Binding("a", "add_plan", "Tambah", show=False),
        Binding("e", "edit_plan", "Ubah", show=False),
        Binding("l", "detail_plan", "Detail & Link", show=False),
        Binding("b", "buy_plan", "Beli", show=False),
        Binding("x", "skip_plan", "Batal beli", show=False),
        Binding("r", "reopen_plan", "Rencanakan", show=False),
        Binding("d", "delete_plan", "Hapus", show=False),
        Binding("g", "cycle_group", "Grup", show=False),
        Binding("G", "open_groups", "Kelola grup", show=False),
        Binding("s", "cycle_status", "Status", show=False),
        Binding("slash", "focus_search", "Cari", show=False),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._group_id: int | None = None
        self._status_idx = 0  # Default: "planned"

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static("Rencana Pembelian", id="title")
            yield Static(id="subtitle")
            with Horizontal(id="filter-bar"):
                yield LabelButton("Grup: Semua (g)", id="cycle-group", classes="chip")
                yield LabelButton("Status: Rencana (s)", id="cycle-status", classes="chip")
                yield LabelButton("Kelola grup (G)", id="open-groups", classes="chip")
            yield Input(
                placeholder="Cari rencana / grup / catatan... (/ untuk cari)",
                id="search-bar",
            )
            yield Static(id="empty")
            yield DataTable(id="table", cursor_type="row", zebra_stripes=False)
            with Horizontal(id="actions"):
                yield LabelButton("Detail & Link", id="detail-plan")
                yield LabelButton("Tambah", id="add-plan", classes="primary")
                yield LabelButton("Ubah", id="edit-plan")
                yield LabelButton("Beli", id="buy-plan", classes="primary")
                yield LabelButton("Batal beli", id="skip-plan")
                yield LabelButton("Rencanakan", id="reopen-plan")
                yield LabelButton("Hapus", id="delete-plan", classes="danger")
                yield LabelButton("Kembali", id="back")
        yield Static(
            "enter/l detail · a tambah · e ubah · b beli · x batal · "
            "g/G grup · s status · / cari · esc kembali",
            id="hint",
        )

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns(
            "Grup",
            "Item",
            "Budget (Min-Max)",
            "Harga Beli",
            "Status",
            "Prioritas",
            "Link",
        )
        self.refresh_view()
        table.focus()

    def on_screen_resume(self) -> None:
        self.refresh_view()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        event.stop()
        self.action_detail_plan()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "search-bar":
            self.refresh_view()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "search-bar":
            event.stop()
            self.query_one(DataTable).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        btn_id = event.button.id
        if btn_id == "cycle-group":
            self.action_cycle_group()
        elif btn_id == "cycle-status":
            self.action_cycle_status()
        elif btn_id == "open-groups":
            self.action_open_groups()
        elif btn_id == "detail-plan":
            self.action_detail_plan()
        elif btn_id == "add-plan":
            self.action_add_plan()
        elif btn_id == "edit-plan":
            self.action_edit_plan()
        elif btn_id == "buy-plan":
            self.action_buy_plan()
        elif btn_id == "skip-plan":
            self.action_skip_plan()
        elif btn_id == "reopen-plan":
            self.action_reopen_plan()
        elif btn_id == "delete-plan":
            self.action_delete_plan()
        elif btn_id == "back":
            self.action_back()

    def refresh_view(self) -> None:
        """Reload filtered purchase plans and summary subtitle."""
        groups = self.service.list_plan_groups(include_archived=False)
        active_group_ids = {g.id for g in groups}
        if self._group_id is not None and self._group_id not in active_group_ids:
            self._group_id = None

        current_group = next((g for g in groups if g.id == self._group_id), None)
        group_label = "Semua" if current_group is None else current_group.name
        self.query_one("#cycle-group", LabelButton).label = f"Grup: {group_label} (g)"

        status_filter = self._STATUS_CYCLE[self._status_idx]
        status_label = (
            "Semua"
            if status_filter is None
            else PLAN_STATUS_LABELS.get(status_filter, status_filter)
        )
        self.query_one("#cycle-status", LabelButton).label = f"Status: {status_label} (s)"

        search_query = self.query_one("#search-bar", Input).value.strip() or None
        plans = self.service.list_plans(
            group=self._group_id,
            status=status_filter,
            search=search_query,
            include_archived_groups=False,
        )

        planned_items = [p for p in plans if p.status == "planned"]
        bought_items = [p for p in plans if p.status == "bought"]
        min_total = sum(p.min_budget for p in planned_items)
        max_total = sum(p.effective_max_budget for p in planned_items)
        actual_total = sum(p.actual_price or 0 for p in bought_items)

        theme = self.active_theme
        success = theme.success or "green"
        warning = theme.warning or "yellow"
        error = theme.error or "red"

        subtitle = Text(f"{len(plans)} item")
        if planned_items:
            subtitle.append(
                f" · est. rencana {format_budget_range(min_total, max_total)}",
                style=warning,
            )
        if bought_items and actual_total > 0:
            subtitle.append(
                f" · terbeli {format_rupiah(actual_total)}",
                style=success,
            )
        self.query_one("#subtitle", Static).update(subtitle)

        table = self.query_one(DataTable)
        old_row = table.cursor_row
        table.clear()

        for item in plans:
            if item.status == "bought":
                st_text = Text("Dibeli", style=success)
            elif item.status == "skipped":
                st_text = Text("Batal", style="dim")
            else:
                st_text = Text("Rencana", style=warning)

            prio_style = (
                error if item.priority == "high" else ("dim" if item.priority == "low" else "")
            )
            qty_prefix = f"{item.quantity}x " if item.quantity > 1 else ""
            actual_str = "-" if item.actual_price is None else format_rupiah(item.actual_price)
            prio_label = PLAN_PRIORITY_LABELS.get(item.priority, item.priority)
            table.add_row(
                Text(item.group_name or "Tanpa Grup", style="dim"),
                Text(f"{qty_prefix}{item.name}"),
                Text(
                    format_budget_range(item.min_budget, item.max_budget),
                    justify="right",
                ),
                Text(
                    actual_str,
                    style=success if item.actual_price else "dim",
                    justify="right",
                ),
                st_text,
                Text(prio_label, style=prio_style),
                Text(
                    str(item.link_count),
                    style="dim" if item.link_count == 0 else "",
                    justify="right",
                ),
                key=str(item.id),
            )

        empty_widget = self.query_one("#empty", Static)
        empty_widget.display = not plans
        empty_widget.update(Text("Belum ada rencana pembelian yang cocok dengan filter."))

        for btn_id in (
            "#detail-plan",
            "#edit-plan",
            "#buy-plan",
            "#skip-plan",
            "#reopen-plan",
            "#delete-plan",
        ):
            self.query_one(btn_id, Button).disabled = not plans

        if plans:
            table.move_cursor(row=min(old_row, len(plans) - 1))

    def _selected_plan_id(self) -> int | None:
        table = self.query_one(DataTable)
        if table.row_count == 0:
            return None
        key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        return None if key is None else int(key)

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

    def action_cycle_group(self) -> None:
        groups = self.service.list_plan_groups(include_archived=False)
        options: list[int | None] = [None, *(g.id for g in groups)]
        try:
            idx = options.index(self._group_id)
            self._group_id = options[(idx + 1) % len(options)]
        except ValueError:
            self._group_id = None
        self.refresh_view()

    def action_cycle_status(self) -> None:
        self._status_idx = (self._status_idx + 1) % len(self._STATUS_CYCLE)
        self.refresh_view()

    def action_open_groups(self) -> None:
        def select_group(group_id: int) -> None:
            self._group_id = group_id

        self.app.push_screen(PlanGroupsScreen(on_select_group=select_group))

    def action_detail_plan(self) -> None:
        plan_id = self._selected_plan_id()
        if plan_id is None:
            self.notify("Tidak ada plan yang dipilih.", severity="warning")
            return
        self.app.push_screen(PlanDetailScreen(plan_id))

    def action_add_plan(self) -> None:
        def on_saved(saved: Plan | None) -> None:
            if saved is None:
                return
            self.refresh_view()
            self.notify(f"Plan '{saved.name}' ditambahkan.")

        self.app.push_screen(
            PlanFormScreen(self.service, default_group_id=self._group_id),
            on_saved,
        )

    def action_edit_plan(self) -> None:
        plan_id = self._selected_plan_id()
        if plan_id is None:
            self.notify("Tidak ada plan yang dipilih.", severity="warning")
            return
        plan = self.service.get_plan(plan_id)

        def on_saved(saved: Plan | None) -> None:
            if saved is None:
                return
            self.refresh_view()
            self.notify(f"Plan '{saved.name}' diperbarui.")

        self.app.push_screen(PlanFormScreen(self.service, initial=plan), on_saved)

    def action_buy_plan(self) -> None:
        plan_id = self._selected_plan_id()
        if plan_id is None:
            self.notify("Tidak ada plan yang dipilih.", severity="warning")
            return
        plan = self.service.get_plan(plan_id)

        def on_bought(saved: Plan | None) -> None:
            if saved is None:
                return
            self.refresh_view()
            self.notify(f"Plan '{saved.name}' ditandai dibeli.")

        self.app.push_screen(PlanBuyScreen(self.service, plan), on_bought)

    def action_skip_plan(self) -> None:
        plan_id = self._selected_plan_id()
        if plan_id is None:
            self.notify("Tidak ada plan yang dipilih.", severity="warning")
            return
        try:
            saved = self.service.mark_plan_skipped(plan_id)
        except NgkosError as err:
            self.notify(str(err), severity="error")
            return
        self.refresh_view()
        self.notify(f"Plan '{saved.name}' ditandai batal.")

    def action_reopen_plan(self) -> None:
        plan_id = self._selected_plan_id()
        if plan_id is None:
            self.notify("Tidak ada plan yang dipilih.", severity="warning")
            return
        try:
            saved = self.service.reopen_plan(plan_id)
        except NgkosError as err:
            self.notify(str(err), severity="error")
            return
        self.refresh_view()
        self.notify(f"Plan '{saved.name}' kembali ke status rencana.")

    def action_delete_plan(self) -> None:
        plan_id = self._selected_plan_id()
        if plan_id is None:
            self.notify("Tidak ada plan yang dipilih.", severity="warning")
            return
        plan = self.service.get_plan(plan_id)

        def on_confirmed(accepted: bool | None) -> None:
            if not accepted:
                return
            try:
                deleted = self.service.delete_plan(plan.id)
            except NgkosError as err:
                self.notify(str(err), severity="error")
                return
            self.refresh_view()
            self.notify(f"Plan '{deleted.name}' dihapus.")

        self.app.push_screen(
            ConfirmModal(f"Hapus rencana pembelian ini?\n\n{plan.name}"),
            on_confirmed,
        )
