"""Form screens for creating/editing plans, buying plans, and adding links."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Select, Static

from ngkos_cli.cli.render import format_budget_range
from ngkos_cli.config import PlanPriority
from ngkos_cli.domain.models import Plan, PlanLink
from ngkos_cli.exceptions import NgkosError
from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.tui.widgets.label_button import LabelButton

__all__ = ("PlanBuyScreen", "PlanFormScreen", "PlanLinkFormScreen")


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

        categories = self._service.list_categories(category_type="expense", include_inactive=False)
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
            initial.account_id if initial and initial.account_id in {a.id for a in accounts} else 0
        )

        yield Static(
            "Ubah Rencana Pembelian" if initial else "Tambah Rencana Pembelian",
            id="title",
        )
        with VerticalScroll(id="form-scroll"), Vertical(id="form-box"):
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
                    "" if not initial or initial.max_budget is None else str(initial.max_budget)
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
                yield LabelButton("Simpan", id="save", classes="primary")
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

        categories = self._service.list_categories(category_type="expense", include_inactive=False)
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
        budget_range = format_budget_range(self._plan.min_budget, self._plan.max_budget)
        yield Static(f"Estimasi budget: {budget_range}", id="subtitle")
        with VerticalScroll(id="form-scroll"), Vertical(id="form-box"):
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
                yield LabelButton("Tandai Dibeli", id="save", classes="primary")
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
        with VerticalScroll(id="form-scroll"), Vertical(id="form-box"):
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
                yield LabelButton("Simpan", id="save", classes="primary")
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
