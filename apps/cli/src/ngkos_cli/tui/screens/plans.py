"""Minimalist TUI screens for grouped future purchase plans and purchase links."""

from __future__ import annotations

from collections.abc import Callable

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, DataTable, Input, Label, Select, Static

from ngkos_cli.utils.formatting import format_rupiah
from ngkos_cli.cli.render import (
    PLAN_PRIORITY_LABELS,
    PLAN_STATUS_LABELS,
    format_budget_range,
    render_plan_detail,
)
from ngkos_cli.tui.widgets import LabelButton
from ngkos_cli.config import PlanPriority, PlanStatus
from ngkos_cli.exceptions import NgkosError
from ngkos_cli.domain.models import Plan, PlanGroup, PlanLink
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.screens.confirm import ConfirmModal
from ngkos_cli.services.transactions import ServiceNgkos


class PlanGroupFormScreen(Screen[PlanGroup | None]):
    """Form screen to create or update a purchase plan group."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", "Batal", show=False),
        Binding("q", "app.quit", "Keluar", show=False),
    ]

    def __init__(
        self, service: ServiceNgkos, initial: PlanGroup | None = None
    ) -> None:
        super().__init__()
        self._service = service
        self._initial = initial

    def compose(self) -> ComposeResult:
        initial = self._initial
        yield Static(
            "Ubah Grup Plan" if initial else "Tambah Grup Plan", id="title"
        )
        with VerticalScroll(id="form-scroll"):
            with Vertical(id="form-box"):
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
                    yield LabelButton("Simpan", id="save")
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

    def __init__(
        self, on_select_group: Callable[[int], None] | None = None
    ) -> None:
        super().__init__()
        self._on_select_group = on_select_group

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static("Grup Rencana Pembelian", id="title")
            yield Static(id="empty")
            yield DataTable(id="table", cursor_type="row", zebra_stripes=False)
            with Horizontal(id="actions"):
                yield LabelButton("Buka grup", id="open-group")
                yield LabelButton("Tambah grup", id="add-group")
                yield LabelButton("Ubah", id="edit-group")
                yield LabelButton("Arsip/Aktif", id="archive-group")
                yield LabelButton("Hapus", id="delete-group")
                yield LabelButton("Kembali", id="back")
        yield Static(
            "enter buka grup · a tambah · e ubah · x arsip · d hapus · esc kembali · q keluar",
            id="hint",
        )

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns(
            "Grup", "Target", "Rencana", "Dibeli", "Batal", "Est. Budget", "Terbeli", "Status"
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
                "-"
                if grp.actual_spent_total == 0
                else format_rupiah(grp.actual_spent_total)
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


class PlanFormScreen(Screen[Plan | None]):
    """Full-screen form for adding or editing a future purchase plan."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", "Batal", show=False),
        Binding("q", "app.quit", "Keluar", show=False),
    ]

    def __init__(
        self,
        service: ServiceNgkos,
        *,
        initial: Plan | None = None,
        default_group_id: int | None = None,
    ) -> None:
        super().__init__()
        self._service = service
        self._initial = initial
        self._default_group_id = default_group_id

    def compose(self) -> ComposeResult:
        initial = self._initial
        groups = self._service.list_plan_groups(include_archived=bool(initial))
        group_options: list[tuple[str, int]] = [("(Tanpa Grup)", 0)]
        group_options.extend((g.name, g.id) for g in groups)

        if initial is not None:
            default_group = initial.group_id or 0
        elif self._default_group_id is not None:
            default_group = self._default_group_id
        else:
            umum = next((g.id for g in groups if g.name.lower() == "umum"), None)
            default_group = umum if umum is not None else (groups[0].id if groups else 0)

        priority_options: list[tuple[str, PlanPriority]] = [
            ("Tinggi (high)", "high"),
            ("Sedang (medium)", "medium"),
            ("Rendah (low)", "low"),
        ]

        categories = self._service.list_categories(
            category_type="expense", include_inactive=False
        )
        cat_options: list[tuple[str, int]] = [("(Tidak ada)", 0)]
        cat_options.extend((c.name, c.id) for c in categories)
        default_cat = (
            initial.category_id
            if initial and initial.category_id in {c.id for c in categories}
            else 0
        )

        accounts = self._service.list_accounts(include_inactive=False)
        acc_options: list[tuple[str, int]] = [("(Tidak ada)", 0)]
        acc_options.extend((a.name, a.id) for a in accounts)
        default_acc = (
            initial.account_id
            if initial and initial.account_id in {a.id for a in accounts}
            else 0
        )

        yield Static(
            "Ubah Rencana Pembelian" if initial else "Tambah Rencana Pembelian",
            id="title",
        )
        with VerticalScroll(id="form-scroll"):
            with Vertical(id="form-box"):
                yield Label("Grup")
                yield Select(
                    group_options,
                    value=default_group,
                    allow_blank=False,
                    id="group",
                )
                yield Label("Nama item / barang")
                yield Input(value=initial.name if initial else "", id="name")
                yield Label("Jumlah (qty)")
                yield Input(
                    value=str(initial.quantity) if initial else "1",
                    id="quantity",
                )
                yield Label("Budget minimum  (0 · 200rb · 1jt)")
                yield Input(
                    value=str(initial.min_budget) if initial else "0",
                    id="min-budget",
                )
                yield Label("Budget maksimum  (opsional, contoh: 500rb)")
                yield Input(
                    value=(
                        ""
                        if not initial or initial.max_budget is None
                        else str(initial.max_budget)
                    ),
                    id="max-budget",
                )
                yield Label("Prioritas")
                yield Select(
                    priority_options,
                    value=initial.priority if initial else "medium",
                    allow_blank=False,
                    id="priority",
                )
                yield Label("Kategori pengeluaran  (opsional)")
                yield Select(
                    cat_options,
                    value=default_cat,
                    allow_blank=False,
                    id="category",
                )
                yield Label("Akun rencana  (opsional)")
                yield Select(
                    acc_options,
                    value=default_acc,
                    allow_blank=False,
                    id="account",
                )
                yield Label("Target tanggal  (opsional: 2027-01-15 · 15/01)")
                yield Input(
                    value=(
                        ""
                        if not initial or initial.target_date is None
                        else initial.target_date.isoformat()
                    ),
                    id="target-date",
                )
                if initial is None:
                    yield Label("Link pembelian awal  (opsional)")
                    yield Input(id="initial-url")
                yield Label("Catatan  (opsional)")
                yield Input(value=initial.note if initial else "", id="note")
                yield Label("", id="error", markup=False)
                with Horizontal(id="buttons"):
                    yield LabelButton("Simpan", id="save")
                    yield LabelButton("Batal", id="cancel")
        yield Static("tab isian · enter catatan: simpan · esc batal · q keluar", id="hint")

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
        if event.input.id == "note":
            self._save()
        else:
            self.focus_next()

    def _save(self) -> None:
        group_val = self.query_one("#group", Select).value
        group_arg = None if group_val in (Select.NULL, 0) else int(str(group_val))

        cat_val = self.query_one("#category", Select).value
        cat_arg = None if cat_val in (Select.NULL, 0) else int(str(cat_val))

        acc_val = self.query_one("#account", Select).value
        acc_arg = None if acc_val in (Select.NULL, 0) else int(str(acc_val))

        prio_val = self.query_one("#priority", Select).value
        prio_arg: PlanPriority = (
            "medium" if prio_val == Select.NULL else str(prio_val)  # type: ignore[assignment]
        )

        name_val = self.query_one("#name", Input).value
        qty_val = self.query_one("#quantity", Input).value
        min_val = self.query_one("#min-budget", Input).value
        max_val = self.query_one("#max-budget", Input).value
        target_val = self.query_one("#target-date", Input).value
        note_val = self.query_one("#note", Input).value

        try:
            if self._initial is None:
                url_val = self.query_one("#initial-url", Input).value
                saved = self._service.add_plan(
                    name_val,
                    group=group_arg if group_arg is not None else "",
                    quantity=qty_val,
                    min_budget=min_val,
                    max_budget=max_val or None,
                    priority=prio_arg,
                    category=cat_arg,
                    account=acc_arg,
                    target_date=target_val or None,
                    note=note_val,
                    initial_url=url_val or None,
                )
            else:
                saved = self._service.update_plan(
                    self._initial.id,
                    group=group_arg if group_arg is not None else "",
                    name=name_val,
                    quantity=qty_val,
                    min_budget=min_val,
                    max_budget=max_val,
                    clear_max_budget=(not max_val.strip()),
                    priority=prio_arg,
                    category=cat_arg,
                    clear_category=(cat_arg is None),
                    account=acc_arg,
                    clear_account=(acc_arg is None),
                    target_date=target_val,
                    clear_target_date=(not target_val.strip()),
                    note=note_val,
                )
        except NgkosError as err:
            self.query_one("#error", Label).update(str(err))
            return

        self.dismiss(saved)


class PlanBuyScreen(Screen[Plan | None]):
    """Form screen for marking a plan as bought and recording actual price."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", "Batal", show=False),
        Binding("q", "app.quit", "Keluar", show=False),
    ]

    def __init__(self, service: ServiceNgkos, plan: Plan) -> None:
        super().__init__()
        self._service = service
        self._plan = plan

    def compose(self) -> ComposeResult:
        links = self._service.list_plan_links(self._plan.id)
        primary_price = next(
            (link.listed_price for link in links if link.is_primary and link.listed_price),
            None,
        )
        default_price = (
            self._plan.actual_price
            or primary_price
            or self._plan.max_budget
            or (self._plan.min_budget if self._plan.min_budget > 0 else None)
        )

        accounts = self._service.list_accounts(include_inactive=False)
        acc_options = [(a.name, a.id) for a in accounts]
        default_acc = (
            self._plan.account_id
            if self._plan.account_id in {a.id for a in accounts}
            else (acc_options[0][1] if acc_options else Select.NULL)
        )

        categories = self._service.list_categories(
            category_type="expense", include_inactive=False
        )
        cat_options = [(c.name, c.id) for c in categories]
        default_cat = (
            self._plan.category_id
            if self._plan.category_id in {c.id for c in categories}
            else (cat_options[0][1] if cat_options else Select.NULL)
        )

        record_options = [
            ("Tidak — hanya tandai dibeli", "no"),
            ("Ya — catat juga sebagai transaksi pengeluaran", "yes"),
        ]

        yield Static(f"Konfirmasi Beli: {self._plan.name}", id="title")
        yield Static(
            f"Estimasi budget: {format_budget_range(self._plan.min_budget, self._plan.max_budget)}",
            id="subtitle",
        )
        with VerticalScroll(id="form-scroll"):
            with Vertical(id="form-box"):
                yield Label("Harga waktu beli  (contoh: 450rb)")
                yield Input(
                    value="" if default_price is None else str(default_price),
                    id="actual-price",
                )
                yield Label("Tanggal beli  (YYYY-MM-DD)")
                yield Input(
                    value=self._service.today().isoformat(),
                    id="purchased-at",
                )
                yield Label("Catat ke transaksi pengeluaran?")
                yield Select(
                    record_options,
                    value="no",
                    allow_blank=False,
                    id="record-expense",
                )
                yield Label("Akun pembayaran")
                if acc_options:
                    yield Select(
                        acc_options,
                        value=default_acc,
                        allow_blank=False,
                        id="account",
                    )
                else:
                    yield Select([], allow_blank=True, id="account", disabled=True)
                yield Label("Kategori pengeluaran")
                if cat_options:
                    yield Select(
                        cat_options,
                        value=default_cat,
                        allow_blank=False,
                        id="category",
                    )
                else:
                    yield Select([], allow_blank=True, id="category", disabled=True)
                yield Label("Catatan")
                yield Input(
                    value=self._plan.note or self._plan.name,
                    id="note",
                )
                yield Label("", id="error", markup=False)
                with Horizontal(id="buttons"):
                    yield LabelButton("Tandai Dibeli", id="save")
                    yield LabelButton("Batal", id="cancel")
        yield Static("tab isian · enter catatan: simpan · esc batal · q keluar", id="hint")

    def on_mount(self) -> None:
        self.query_one("#actual-price", Input).focus()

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
        if event.input.id == "note":
            self._save()
        else:
            self.focus_next()

    def _save(self) -> None:
        price_val = self.query_one("#actual-price", Input).value
        date_val = self.query_one("#purchased-at", Input).value
        record_val = self.query_one("#record-expense", Select).value
        acc_val = self.query_one("#account", Select).value
        cat_val = self.query_one("#category", Select).value
        note_val = self.query_one("#note", Input).value

        record_tx = record_val == "yes"
        acc_arg = None if acc_val == Select.NULL else int(str(acc_val))
        cat_arg = None if cat_val == Select.NULL else int(str(cat_val))

        try:
            saved = self._service.mark_plan_bought(
                self._plan.id,
                actual_price=price_val or None,
                purchased_at=date_val,
                record_expense=record_tx,
                account=acc_arg,
                category=cat_arg,
                note=note_val,
            )
        except NgkosError as err:
            self.query_one("#error", Label).update(str(err))
            return
        self.dismiss(saved)


class PlanLinkFormScreen(Screen[PlanLink | None]):
    """Form screen for adding a purchase link to a plan."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", "Batal", show=False),
        Binding("q", "app.quit", "Keluar", show=False),
    ]

    def __init__(self, service: ServiceNgkos, plan_id: int) -> None:
        super().__init__()
        self._service = service
        self._plan_id = plan_id

    def compose(self) -> ComposeResult:
        primary_options = [
            ("Tidak", "no"),
            ("Ya — jadikan link utama", "yes"),
        ]
        yield Static("Tambah Link Pembelian", id="title")
        with VerticalScroll(id="form-scroll"):
            with Vertical(id="form-box"):
                yield Label("Label / Toko  (contoh: Tokopedia Official)")
                yield Input(id="link-title")
                yield Label("URL pembelian")
                yield Input(id="url")
                yield Label("Harga tertera di link  (opsional)")
                yield Input(id="listed-price")
                yield Label("Jadikan link utama?")
                yield Select(
                    primary_options,
                    value="no",
                    allow_blank=False,
                    id="is-primary",
                )
                yield Label("", id="error", markup=False)
                with Horizontal(id="buttons"):
                    yield LabelButton("Simpan", id="save")
                    yield LabelButton("Batal", id="cancel")
        yield Static("tab isian · enter harga: simpan · esc batal · q keluar", id="hint")

    def on_mount(self) -> None:
        self.query_one("#link-title", Input).focus()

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
        if event.input.id == "listed-price":
            self._save()
        else:
            self.focus_next()

    def _save(self) -> None:
        title_val = self.query_one("#link-title", Input).value
        url_val = self.query_one("#url", Input).value
        price_val = self.query_one("#listed-price", Input).value
        primary_val = self.query_one("#is-primary", Select).value

        try:
            saved = self._service.add_plan_link(
                self._plan_id,
                url_val,
                title=title_val,
                listed_price=price_val or None,
                is_primary=(primary_val == "yes"),
            )
        except NgkosError as err:
            self.query_one("#error", Label).update(str(err))
            return
        self.dismiss(saved)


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
                yield LabelButton("Tambah link", id="add-link")
                yield LabelButton("Link utama", id="primary-link")
                yield LabelButton("Hapus link", id="delete-link")
                yield LabelButton("Beli", id="buy-plan")
                yield LabelButton("Batal beli", id="skip-plan")
                yield LabelButton("Rencanakan", id="reopen-plan")
                yield LabelButton("Ubah plan", id="edit-plan")
                yield LabelButton("Kembali", id="back")
        yield Static(
            "a tambah link · p utama · d hapus link · b beli · x batal · r rencanakan · e ubah · esc kembali",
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
            table.add_row(
                Text("*" if link.is_primary else "", style=f"bold {accent}"),
                Text(link.title or "-", style="" if link.title else "dim"),
                Text(
                    "-" if link.listed_price is None else format_rupiah(link.listed_price),
                    justify="right",
                ),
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

        self.app.push_screen(
            PlanLinkFormScreen(self.service, self._plan_id), on_saved
        )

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

        self.app.push_screen(
            ConfirmModal("Hapus link pembelian yang dipilih?"), on_confirmed
        )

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

        self.app.push_screen(
            PlanFormScreen(self.service, initial=plan), on_saved
        )


class PlansScreen(NgkosBaseScreen):
    """Main grouped purchase plans browser with status, group, and search filters."""

    _STATUS_CYCLE: tuple[PlanStatus | None, ...] = ("planned", None, "bought", "skipped")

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
                yield LabelButton("Grup: Semua (g)", id="cycle-group")
                yield LabelButton("Status: Rencana (s)", id="cycle-status")
                yield LabelButton("Kelola grup (G)", id="open-groups")
            yield Input(
                placeholder="Cari rencana / grup / catatan... (/ untuk cari)",
                id="search-bar",
            )
            yield Static(id="empty")
            yield DataTable(id="table", cursor_type="row", zebra_stripes=False)
            with Horizontal(id="actions"):
                yield LabelButton("Detail & Link", id="detail-plan")
                yield LabelButton("Tambah", id="add-plan")
                yield LabelButton("Ubah", id="edit-plan")
                yield LabelButton("Beli", id="buy-plan")
                yield LabelButton("Batal beli", id="skip-plan")
                yield LabelButton("Rencanakan", id="reopen-plan")
                yield LabelButton("Hapus", id="delete-plan")
                yield LabelButton("Kembali", id="back")
        yield Static(
            "enter/l detail · a tambah · e ubah · b beli · x batal · g/G grup · s status · / cari · esc kembali",
            id="hint",
        )

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns(
            "Grup", "Item", "Budget (Min-Max)", "Harga Beli", "Status", "Prioritas", "Link"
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

        current_group = next(
            (g for g in groups if g.id == self._group_id), None
        )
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
                error
                if item.priority == "high"
                else ("dim" if item.priority == "low" else "")
            )
            qty_prefix = f"{item.quantity}x " if item.quantity > 1 else ""
            actual_str = (
                "-" if item.actual_price is None else format_rupiah(item.actual_price)
            )
            table.add_row(
                Text(item.group_name or "Tanpa Grup", style="dim"),
                Text(f"{qty_prefix}{item.name}"),
                Text(format_budget_range(item.min_budget, item.max_budget), justify="right"),
                Text(
                    actual_str,
                    style=success if item.actual_price else "dim",
                    justify="right",
                ),
                st_text,
                Text(PLAN_PRIORITY_LABELS.get(item.priority, item.priority), style=prio_style),
                Text(str(item.link_count), style="dim" if item.link_count == 0 else "", justify="right"),
                key=str(item.id),
            )

        empty_widget = self.query_one("#empty", Static)
        empty_widget.display = not plans
        empty_widget.update(
            Text("Belum ada rencana pembelian yang cocok dengan filter.")
        )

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

        self.app.push_screen(
            PlanFormScreen(self.service, initial=plan), on_saved
        )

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
