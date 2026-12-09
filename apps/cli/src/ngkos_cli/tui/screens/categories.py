"""Category management screens."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, DataTable, Input, Label, Select, Static

from ngkos_cli.tui.widgets import LabelButton
from ngkos_cli.config import CategoryType
from ngkos_cli.exceptions import NgkosError
from ngkos_cli.domain.models import Category
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.services.transactions import ServiceNgkos


class CategoryFormScreen(Screen[Category | None]):
    """Form screen to create a new income or expense category."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", "Batal", show=False),
        Binding("q", "app.quit", "Keluar", show=False),
    ]

    def __init__(self, service: ServiceNgkos) -> None:
        super().__init__()
        self._service = service

    def compose(self) -> ComposeResult:
        type_options: list[tuple[str, CategoryType]] = [
            ("Pengeluaran (expense)", "expense"),
            ("Pemasukan (income)", "income"),
        ]
        yield Static("Tambah Kategori", id="title")
        with VerticalScroll(id="form-scroll"):
            with Vertical(id="form-box"):
                yield Label("Nama kategori")
                yield Input(id="name")
                yield Label("Tipe")
                yield Select(
                    type_options,
                    value="expense",
                    allow_blank=False,
                    id="category-type",
                )
                yield Label("", id="error", markup=False)
                with Horizontal(id="buttons"):
                    yield LabelButton("Simpan", id="save")
                    yield LabelButton("Batal", id="cancel")
        yield Static("tab isian · esc batal · q keluar", id="hint")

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
        if event.input.id == "name":
            self._save()

    def _save(self) -> None:
        cat_type = self.query_one("#category-type", Select).value
        if cat_type == Select.NULL:
            self.query_one("#error", Label).update("Pilih tipe kategori.")
            return
        try:
            saved = self._service.add_category(
                name=self.query_one("#name", Input).value,
                category_type=str(cat_type),  # type: ignore[arg-type]
            )
        except NgkosError as err:
            self.query_one("#error", Label).update(str(err))
            return
        self.dismiss(saved)


class CategoriesScreen(NgkosBaseScreen):
    """Display categories and allow adding or toggling active status."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "back", "Kembali", show=False),
        Binding("a", "add_category", "Tambah", show=False),
        Binding("x", "toggle_category", "Aktif/Nonaktif", show=False),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static("Daftar Kategori", id="title")
            yield Static(id="empty")
            yield DataTable(id="table", cursor_type="row", zebra_stripes=False)
            with Horizontal(id="actions"):
                yield LabelButton("Tambah kategori", id="add-category")
                yield LabelButton("Aktif/Nonaktif", id="toggle-category")
                yield LabelButton("Kembali", id="back")
        yield Static("a tambah · x aktif/nonaktif · esc kembali · q keluar", id="hint")

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_columns("Nama", "Tipe", "Status")
        self.refresh_view()
        table.focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        btn_id = event.button.id
        if btn_id == "add-category":
            self.action_add_category()
        elif btn_id == "toggle-category":
            self.action_toggle_category()
        elif btn_id == "back":
            self.action_back()

    def refresh_view(self) -> None:
        """Reload all categories."""
        categories = self.service.list_categories(include_inactive=True)
        table = self.query_one(DataTable)
        old_row = table.cursor_row
        table.clear()

        theme = self.active_theme
        success = theme.success or "green"
        error = theme.error or "red"

        for cat in categories:
            type_label = "Pemasukan" if cat.type == "income" else "Pengeluaran"
            type_style = success if cat.type == "income" else error
            status_text = Text(
                "Aktif" if cat.is_active else "Nonaktif",
                style=success if cat.is_active else "dim",
            )
            table.add_row(
                Text(cat.name),
                Text(type_label, style=type_style),
                status_text,
                key=str(cat.id),
            )

        empty_widget = self.query_one("#empty", Static)
        empty_widget.display = not categories
        empty_widget.update(Text("Belum ada kategori."))
        self.query_one("#toggle-category", Button).disabled = not categories
        if categories:
            table.move_cursor(row=min(old_row, len(categories) - 1))

    def _selected_category_id(self) -> int | None:
        table = self.query_one(DataTable)
        if table.row_count == 0:
            return None
        key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        return None if key is None else int(key)

    def action_add_category(self) -> None:
        def on_saved(saved: Category | None) -> None:
            if saved is None:
                return
            self.refresh_view()
            self.notify(f"Kategori '{saved.name}' ditambahkan.")

        self.app.push_screen(CategoryFormScreen(self.service), on_saved)

    def action_toggle_category(self) -> None:
        cat_id = self._selected_category_id()
        if cat_id is None:
            self.notify("Tidak ada kategori yang dipilih.", severity="warning")
            return
        try:
            cat = self.service.toggle_category(cat_id)
        except NgkosError as err:
            self.notify(str(err), severity="error")
            return
        self.refresh_view()
        label = "aktif" if cat.is_active else "nonaktif"
        self.notify(f"Kategori '{cat.name}' sekarang {label}.")
