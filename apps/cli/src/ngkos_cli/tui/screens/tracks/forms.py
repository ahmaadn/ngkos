"""Form screen for creating and editing transaction tracks."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Input, Label, SelectionList, Static
from textual.widgets.selection_list import Selection

from ngkos_cli.domain.models import Category, Track
from ngkos_cli.exceptions import NgkosError
from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.tui import messages
from ngkos_cli.tui.widgets.label_button import LabelButton

__all__ = ("TrackFormScreen",)


class TrackFormScreen(Screen[Track | None]):
    """Form screen to create or update a transaction track and its categories."""

    CSS = """
    TrackFormScreen #category-filter {
        height: 3;
        width: 100%;
        padding: 0 1;
        border: round $surface-lighten-1;
        background: $background;
    }
    TrackFormScreen #category-filter:focus {
        border: round $accent;
    }
    TrackFormScreen #category-list {
        height: 10;
        width: 100%;
        margin-top: 1;
        border: round $surface-lighten-1;
        background: $background;
    }
    TrackFormScreen #category-list:focus {
        border: round $accent;
    }
    TrackFormScreen #selected-count {
        color: $text-muted;
        height: auto;
        margin-top: 0;
    }
    """

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", "Batal", show=False),
        Binding("ctrl+s", "save", "Simpan", show=False),
        Binding("q", "app.quit", "Keluar", show=False),
    ]

    def __init__(self, service: ServiceNgkos, initial: Track | None = None) -> None:
        super().__init__()
        self._service = service
        self._initial = initial
        self._selected_ids: set[int] = set(initial.category_ids) if initial else set()
        self._all_categories: list[Category] = self._load_available_categories()

    def _load_available_categories(self) -> list[Category]:
        """Include active categories plus any inactive ones already linked to this track."""
        linked = set(self._initial.category_ids) if self._initial else set()
        categories = self._service.list_categories(include_inactive=True)
        visible = [cat for cat in categories if cat.is_active or cat.id in linked]
        visible.sort(key=lambda cat: (cat.type, cat.name.lower()))
        return visible

    def compose(self) -> ComposeResult:
        initial = self._initial
        title = messages.TRACK_FORM_EDIT_TITLE if initial else messages.TRACK_FORM_CREATE_TITLE
        yield Static(title, id="title")
        with VerticalScroll(id="form-scroll"), Vertical(id="form-box"):
            yield Label("Nama track  (contoh: Biaya Kos & Makan, Pemasukan Utama)")
            yield Input(value=initial.name if initial else "", id="name")
            yield Label("Deskripsi  (opsional)")
            yield Input(value=initial.description if initial else "", id="description")
            yield Label("Pilih kategori  (spasi untuk centang/lepas)")
            yield Input(placeholder="Filter nama kategori...", id="category-filter")
            yield SelectionList[int](id="category-list")
            yield Static(id="selected-count")
            yield Label("Urutan tampilan  (angka, default 0)")
            yield Input(
                value=str(initial.sort_order) if initial else "0",
                id="sort-order",
            )
            yield Label("", id="error", markup=False)
            with Horizontal(id="buttons"):
                yield LabelButton(messages.ACTION_SAVE, id="save", classes="primary")
                yield LabelButton(messages.ACTION_CANCEL, id="cancel")
        yield Static(messages.TRACK_FORM_HINT, id="hint")

    def on_mount(self) -> None:
        self._rebuild_category_list("")
        self.query_one("#name", Input).focus()

    def _rebuild_category_list(self, query: str) -> None:
        selection_list = self.query_one("#category-list", SelectionList)
        normalized = query.strip().lower()
        matching = [
            cat
            for cat in self._all_categories
            if not normalized
            or normalized in cat.name.lower()
            or normalized in ("masuk" if cat.type == "income" else "keluar")
        ]
        options: list[Selection[int]] = []
        for cat in matching:
            type_badge = "Masuk" if cat.type == "income" else "Keluar"
            suffix = "" if cat.is_active else " (nonaktif)"
            label = f"{cat.name} [{type_badge}]{suffix}"
            options.append(Selection(label, cat.id, initial_state=(cat.id in self._selected_ids)))

        selection_list.clear_options()
        if options:
            selection_list.add_options(options)
            selection_list.highlighted = 0
        self._update_selected_count()

    def _update_selected_count(self) -> None:
        self.query_one("#selected-count", Static).update(
            f"{len(self._selected_ids)} kategori dipilih"
        )

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "category-filter":
            self._rebuild_category_list(event.value)

    def on_selection_list_selection_toggled(
        self, event: SelectionList.SelectionToggled[int]
    ) -> None:
        value = event.selection.value
        if value in event.selection_list.selected:
            self._selected_ids.add(value)
        else:
            self._selected_ids.discard(value)
        self._update_selected_count()

    def action_cancel(self) -> None:
        self.dismiss(None)

    def action_save(self) -> None:
        self._save()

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
        order_val = self.query_one("#sort-order", Input).value
        category_ids = sorted(self._selected_ids)
        try:
            if self._initial is None:
                saved = self._service.create_track(
                    name_val,
                    description=desc_val,
                    sort_order=order_val,
                    categories=category_ids,
                )
            else:
                saved = self._service.update_track(
                    self._initial.id,
                    name=name_val,
                    description=desc_val,
                    sort_order=order_val,
                    categories=category_ids,
                )
        except NgkosError as err:
            self.query_one("#error", Label).update(str(err))
            return
        self.dismiss(saved)
