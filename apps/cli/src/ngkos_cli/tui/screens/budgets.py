"""Monthly budget management screens."""

from __future__ import annotations

from datetime import date

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, DataTable, Input, Label, Select, Static

from ngkos_cli import config
from ngkos_cli.utils.dates import format_month_key, month_name, shift_month, start_of_month
from ngkos_cli.utils.formatting import format_rupiah
from ngkos_cli.tui.widgets import LabelButton
from ngkos_cli.exceptions import NgkosError
from ngkos_cli.domain.models import BudgetStatus
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.screens.confirm import ConfirmModal
from ngkos_cli.services.transactions import ServiceNgkos


class BudgetFormScreen(Screen[BudgetStatus | None]):
    """Form screen to set or update a monthly category budget."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", "Batal", show=False),
        Binding("q", "app.quit", "Keluar", show=False),
    ]

    def __init__(self, service: ServiceNgkos, active_month: date) -> None:
        super().__init__()
        self._service = service
        self._active_month = active_month
        self._can_submit = True

    def compose(self) -> ComposeResult:
        categories = self._service.list_categories(
            category_type="expense", include_inactive=False
        )
        cat_options = [(c.name, c.id) for c in categories]
        missing_msg = ""
        if not cat_options:
            missing_msg = "Belum ada kategori pengeluaran aktif."
            self._can_submit = False

        yield Static("Atur Anggaran Bulanan", id="title")
        with VerticalScroll(id="form-scroll"):
            with Vertical(id="form-box"):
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

                yield Label("Batas anggaran  (500rb · 1,5jt)")
                yield Input(id="limit-amount")
                yield Label("Bulan  (YYYY-MM)")
                yield Input(value=format_month_key(self._active_month), id="month")
                yield Label(missing_msg, id="error", markup=False)
                with Horizontal(id="buttons"):
                    yield LabelButton(
                        "Simpan", id="save", disabled=not self._can_submit
                    )
                    yield LabelButton("Batal", id="cancel")
        yield Static("tab isian · enter bulan: simpan · esc batal · q keluar", id="hint")

    def on_mount(self) -> None:
        self.query_one("#limit-amount", Input).focus()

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
        if event.input.id == "month" and self._can_submit:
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
        limit_raw = self.query_one("#limit-amount", Input).value
        month_raw = self.query_one("#month", Input).value
        try:
            saved = self._service.set_budget(
                int(str(cat_val)), limit_raw, month_raw
            )
        except NgkosError as err:
            self.query_one("#error", Label).update(str(err))
            return
        self.dismiss(saved)


class BudgetsScreen(NgkosBaseScreen):
    """Browse, create, update, and remove monthly expense budgets."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "back", "Kembali", show=False),
        Binding("a", "add_budget", "Atur anggaran", show=False),
        Binding("d", "delete_budget", "Hapus", show=False),
        Binding("b", "shift_month(-1)", "Bulan lalu", show=False),
        Binding("n", "shift_month(1)", "Bulan depan", show=False),
        Binding("t", "current_month", "Bulan ini", show=False),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static("Anggaran Bulanan", id="title")
            with Horizontal(id="month-nav"):
                yield LabelButton("‹", id="prev-month")
                yield Static(id="month-label")
                yield LabelButton("›", id="next-month")
                yield LabelButton("Bulan ini", id="current-month")
            yield Static(id="empty")
            yield DataTable(id="table", cursor_type="row", zebra_stripes=False)
            with Horizontal(id="actions"):
                yield LabelButton("Atur anggaran", id="add-budget")
                yield LabelButton("Hapus", id="delete-budget")
                yield LabelButton("Kembali", id="back")
        yield Static(
            "a atur · d hapus · b/n/t bulan · esc kembali · q keluar", id="hint"
        )

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns("Kategori", "Batas", "Terpakai", "Sisa", "Pakai %")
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
        elif btn_id == "add-budget":
            self.action_add_budget()
        elif btn_id == "delete-budget":
            self.action_delete_budget()
        elif btn_id == "back":
            self.action_back()

    def refresh_view(self) -> None:
        """Reload monthly budget progress rows."""
        month = self.ngkos.active_month
        statuses = self.service.list_budget_statuses(month)
        table = self.query_one(DataTable)
        old_row = table.cursor_row
        table.clear()
        self.query_one("#month-label", Static).update(month_name(month))

        theme = self.active_theme
        success = theme.success or "green"
        warning = theme.warning or "yellow"
        error = theme.error or "red"

        for item in statuses:
            if item.usage_percent >= 100.0:
                pct_style = f"bold {error}"
            elif item.usage_percent >= config.BUDGET_WARNING_PERCENT:
                pct_style = f"bold {warning}"
            else:
                pct_style = success
            rem_style = error if item.remaining_amount < 0 else success
            table.add_row(
                Text(item.category_name),
                Text(format_rupiah(item.limit_amount), justify="right"),
                Text(format_rupiah(item.spent_amount), justify="right"),
                Text(
                    format_rupiah(item.remaining_amount),
                    style=rem_style,
                    justify="right",
                ),
                Text(f"{item.usage_percent:.1f}%", style=pct_style, justify="right"),
                key=str(item.category_id),
            )

        empty_widget = self.query_one("#empty", Static)
        empty_widget.display = not statuses
        empty_widget.update(
            Text(f"Belum ada anggaran di {month_name(month)}.")
        )
        self.query_one("#delete-budget", Button).disabled = not statuses
        if statuses:
            table.move_cursor(row=min(old_row, len(statuses) - 1))

    def _selected_category_id(self) -> int | None:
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

    def action_add_budget(self) -> None:
        def on_saved(saved: BudgetStatus | None) -> None:
            if saved is None:
                return
            year, mon = (int(p) for p in saved.month.split("-"))
            self.ngkos.active_month = date(year, mon, 1)
            self.refresh_view()
            self.notify(
                f"Anggaran {saved.category_name} ({saved.month}): {format_rupiah(saved.limit_amount)}"
            )

        self.app.push_screen(
            BudgetFormScreen(self.service, self.ngkos.active_month),
            on_saved,
        )

    def action_delete_budget(self) -> None:
        cat_id = self._selected_category_id()
        if cat_id is None:
            self.notify("Tidak ada anggaran yang dipilih.", severity="warning")
            return
        month_key = format_month_key(self.ngkos.active_month)

        def on_confirmed(accepted: bool | None) -> None:
            if not accepted:
                return
            try:
                removed = self.service.remove_budget(cat_id, month_key)
            except NgkosError as err:
                self.notify(str(err), severity="error")
                return
            self.refresh_view()
            self.notify(f"Anggaran {removed.name} ({month_key}) dihapus.")

        self.app.push_screen(
            ConfirmModal(f"Hapus anggaran terpilih untuk {month_key}?"),
            on_confirmed,
        )
