"""Recurring bills list, creation, and payment screens."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, DataTable, Input, Label, Select, Static

from ngkos_cli.utils.dates import month_name, shift_month, start_of_month
from ngkos_cli.utils.formatting import format_rupiah
from ngkos_cli.tui.widgets import LabelButton
from ngkos_cli.exceptions import NgkosError
from ngkos_cli.domain.models import RecurringBill, Transaction
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.services.transactions import ServiceNgkos


class BillFormScreen(Screen[RecurringBill | None]):
    """Form screen to create a recurring monthly bill template."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", "Batal", show=False),
        Binding("q", "app.quit", "Keluar", show=False),
    ]

    def __init__(self, service: ServiceNgkos) -> None:
        super().__init__()
        self._service = service
        self._can_submit = True

    def compose(self) -> ComposeResult:
        categories = self._service.list_categories(
            category_type="expense", include_inactive=False
        )
        cat_options = [(c.name, c.id) for c in categories]
        accounts = self._service.list_accounts(include_inactive=False)
        acc_options: list[tuple[str, int]] = [("(Tidak ada)", 0)]
        acc_options.extend((a.name, a.id) for a in accounts)

        missing_msg = ""
        if not cat_options:
            missing_msg = "Belum ada kategori pengeluaran aktif."
            self._can_submit = False

        yield Static("Tambah Tagihan Rutin", id="title")
        with VerticalScroll(id="form-scroll"):
            with Vertical(id="form-box"):
                yield Label("Nama tagihan  (contoh: Sewa Kos)")
                yield Input(id="name")
                yield Label("Nominal  (contoh: 850rb)")
                yield Input(id="amount")
                yield Label("Kategori pengeluaran")
                if cat_options:
                    yield Select(
                        cat_options,
                        value=cat_options[0][1],
                        allow_blank=False,
                        id="category",
                    )
                else:
                    yield Select([], allow_blank=True, id="category", disabled=True)
                yield Label("Tanggal jatuh tempo  (1-31)")
                yield Input(value="1", id="due-day")
                yield Label("Akun default")
                yield Select(
                    acc_options,
                    value=0,
                    allow_blank=False,
                    id="default-account",
                )
                yield Label(missing_msg, id="error", markup=False)
                with Horizontal(id="buttons"):
                    yield LabelButton(
                        "Simpan", id="save", disabled=not self._can_submit
                    )
                    yield LabelButton("Batal", id="cancel")
        yield Static("tab isian · enter jatuh tempo: simpan · esc batal · q keluar", id="hint")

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
        if event.input.id == "due-day" and self._can_submit:
            self._save()
        else:
            self.focus_next()

    def _save(self) -> None:
        if not self._can_submit:
            return
        cat_val = self.query_one("#category", Select).value
        if cat_val == Select.NULL:
            self.query_one("#error", Label).update("Pilih kategori terlebih dahulu.")
            return
        acc_val = self.query_one("#default-account", Select).value
        default_acc = None if acc_val in (Select.NULL, 0) else int(str(acc_val))

        try:
            saved = self._service.add_recurring_bill(
                name=self.query_one("#name", Input).value,
                amount=self.query_one("#amount", Input).value,
                category=int(str(cat_val)),
                due_day=self.query_one("#due-day", Input).value,
                default_account=default_acc,
            )
        except NgkosError as err:
            self.query_one("#error", Label).update(str(err))
            return
        self.dismiss(saved)


class PayBillScreen(Screen[Transaction | None]):
    """Form screen to record a payment for an existing recurring bill."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", "Batal", show=False),
        Binding("q", "app.quit", "Keluar", show=False),
    ]

    def __init__(self, service: ServiceNgkos, bill: RecurringBill) -> None:
        super().__init__()
        self._service = service
        self._bill = bill
        self._can_submit = True

    def compose(self) -> ComposeResult:
        accounts = self._service.list_accounts(include_inactive=False)
        acc_options = [(a.name, a.id) for a in accounts]
        missing_msg = ""
        if not acc_options:
            missing_msg = "Belum ada akun aktif."
            self._can_submit = False

        default_acc_id = (
            self._bill.default_account_id
            if self._bill.default_account_id in {a.id for a in accounts}
            else (acc_options[0][1] if acc_options else Select.NULL)
        )

        yield Static(f"Bayar Tagihan: {self._bill.name}", id="title")
        with VerticalScroll(id="form-scroll"):
            with Vertical(id="form-box"):
                yield Label("Nominal")
                yield Input(value=str(self._bill.amount), id="amount")
                yield Label("Akun pembayaran")
                if acc_options:
                    yield Select(
                        acc_options,
                        value=default_acc_id,
                        allow_blank=False,
                        id="account",
                    )
                else:
                    yield Select([], allow_blank=True, id="account", disabled=True)
                yield Label("Catatan")
                yield Input(value=f"Bayar {self._bill.name}", id="note")
                yield Label("Tanggal")
                yield Input(value=self._service.today().isoformat(), id="tx-date")
                yield Label(missing_msg, id="error", markup=False)
                with Horizontal(id="buttons"):
                    yield LabelButton(
                        "Bayar", id="save", disabled=not self._can_submit
                    )
                    yield LabelButton("Batal", id="cancel")
        yield Static("tab isian · enter tanggal: bayar · esc batal · q keluar", id="hint")

    def on_mount(self) -> None:
        self.query_one("#note", Input).focus()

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
        if event.input.id == "tx-date" and self._can_submit:
            self._save()
        else:
            self.focus_next()

    def _save(self) -> None:
        if not self._can_submit:
            return
        acc_val = self.query_one("#account", Select).value
        if acc_val == Select.NULL:
            self.query_one("#error", Label).update("Pilih akun terlebih dahulu.")
            return
        try:
            tx = self._service.pay_recurring_bill(
                self._bill.id,
                note=self.query_one("#note", Input).value,
                transaction_date=self.query_one("#tx-date", Input).value,
                account=int(str(acc_val)),
                amount=self.query_one("#amount", Input).value,
            )
        except NgkosError as err:
            self.query_one("#error", Label).update(str(err))
            return
        self.dismiss(tx)


class BillsScreen(NgkosBaseScreen):
    """Browse recurring bills, record payments, add templates, and toggle status."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "back", "Kembali", show=False),
        Binding("p", "pay_bill", "Bayar", show=False),
        Binding("a", "add_bill", "Tambah", show=False),
        Binding("x", "toggle_bill", "Aktif/Nonaktif", show=False),
        Binding("b", "shift_month(-1)", "Bulan lalu", show=False),
        Binding("n", "shift_month(1)", "Bulan depan", show=False),
        Binding("t", "current_month", "Bulan ini", show=False),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static("Tagihan Rutin", id="title")
            with Horizontal(id="month-nav"):
                yield LabelButton("‹", id="prev-month")
                yield Static(id="month-label")
                yield LabelButton("›", id="next-month")
                yield LabelButton("Bulan ini", id="current-month")
            yield Static(id="empty")
            yield DataTable(id="table", cursor_type="row", zebra_stripes=False)
            with Horizontal(id="actions"):
                yield LabelButton("Bayar", id="pay-bill")
                yield LabelButton("Tambah", id="add-bill")
                yield LabelButton("Aktif/Nonaktif", id="toggle-bill")
                yield LabelButton("Kembali", id="back")
        yield Static(
            "p bayar · a tambah · x aktif/nonaktif · b/n/t bulan · esc kembali · q keluar",
            id="hint",
        )

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns(
            "Nama", "Jatuh Tempo", "Kategori", "Akun Default", "Nominal", "Status"
        )
        self.refresh_view()
        table.focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        btn_id = event.button.id
        if btn_id == "prev-month":
            self.action_shift_month(-1)
        elif btn_id == "next-month":
            self.action_shift_month(1)
        elif btn_id == "current-month":
            self.action_current_month()
        elif btn_id == "pay-bill":
            self.action_pay_bill()
        elif btn_id == "add-bill":
            self.action_add_bill()
        elif btn_id == "toggle-bill":
            self.action_toggle_bill()
        elif btn_id == "back":
            self.action_back()

    def refresh_view(self) -> None:
        """Reload recurring bills and monthly payment statuses."""
        month = self.ngkos.active_month
        statuses = self.service.list_recurring_bills(month, include_inactive=True)
        table = self.query_one(DataTable)
        old_row = table.cursor_row
        table.clear()
        self.query_one("#month-label", Static).update(month_name(month))

        theme = self.active_theme
        success = theme.success or "green"
        warning = theme.warning or "yellow"

        for item in statuses:
            bill = item.bill
            if not bill.is_active:
                status_text = Text("Nonaktif", style="dim")
            elif item.is_paid:
                status_text = Text("Lunas", style=success)
            else:
                status_text = Text("Belum bayar", style=warning)

            table.add_row(
                Text(bill.name),
                Text(f"Tgl {bill.due_day:02d}"),
                Text(bill.category_name),
                Text(bill.default_account_name or "-", style="dim"),
                Text(format_rupiah(bill.amount), justify="right"),
                status_text,
                key=str(bill.id),
            )

        empty_widget = self.query_one("#empty", Static)
        empty_widget.display = not statuses
        empty_widget.update(Text("Belum ada tagihan rutin."))
        self.query_one("#pay-bill", Button).disabled = not statuses
        self.query_one("#toggle-bill", Button).disabled = not statuses
        if statuses:
            table.move_cursor(row=min(old_row, len(statuses) - 1))

    def _selected_bill_id(self) -> int | None:
        table = self.query_one(DataTable)
        if table.row_count == 0:
            return None
        key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        return None if key is None else int(key)

    def action_shift_month(self, offset: int) -> None:
        self.ngkos.active_month = shift_month(self.ngkos.active_month, offset)
        self.refresh_view()

    def action_current_month(self) -> None:
        self.ngkos.active_month = start_of_month(self.service.today())
        self.refresh_view()

    def action_add_bill(self) -> None:
        def on_saved(saved: RecurringBill | None) -> None:
            if saved is None:
                return
            self.refresh_view()
            self.notify(f"Tagihan '{saved.name}' ditambahkan.")

        self.app.push_screen(BillFormScreen(self.service), on_saved)

    def action_pay_bill(self) -> None:
        bill_id = self._selected_bill_id()
        if bill_id is None:
            self.notify("Tidak ada tagihan yang dipilih.", severity="warning")
            return
        bill = self.service.resolve_bill(bill_id)
        if not bill.is_active:
            self.notify(
                f"Tagihan '{bill.name}' sedang nonaktif.", severity="warning"
            )
            return

        def on_paid(tx: Transaction | None) -> None:
            if tx is None:
                return
            self.ngkos.active_month = start_of_month(tx.transaction_date)
            self.refresh_view()
            self.notify(
                f"Tagihan dibayar: {tx.note} {format_rupiah(tx.amount)}"
            )

        self.app.push_screen(PayBillScreen(self.service, bill), on_paid)

    def action_toggle_bill(self) -> None:
        bill_id = self._selected_bill_id()
        if bill_id is None:
            self.notify("Tidak ada tagihan yang dipilih.", severity="warning")
            return
        try:
            bill = self.service.toggle_recurring_bill(bill_id)
        except NgkosError as err:
            self.notify(str(err), severity="error")
            return
        self.refresh_view()
        label = "aktif" if bill.is_active else "nonaktif"
        self.notify(f"Tagihan '{bill.name}' sekarang {label}.")
