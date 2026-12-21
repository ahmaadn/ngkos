"""Track detail screen with KPI summary, trend chart, category bars, and transactions."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, DataTable, Input, Static

from ngkos_cli import config
from ngkos_cli.cli.render import (
    TRACK_PERIOD_LABELS,
    TRACK_PERIOD_SHORT_LABELS,
    build_transaction_cells,
    render_track_category_bars,
    render_track_summary_grid,
)
from ngkos_cli.config import TrackPeriod
from ngkos_cli.domain.models import Track
from ngkos_cli.exceptions import InvalidInputError, NgkosError, TrackNotFoundError
from ngkos_cli.tui import messages
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.screens.confirm import ConfirmModal
from ngkos_cli.tui.screens.tracks.forms import TrackFormScreen
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.tui.widgets.month_nav import MonthNav
from ngkos_cli.tui.widgets.track_card import resolve_track_dot_colors
from ngkos_cli.tui.widgets.trend_bar_chart import TrendBarChart
from ngkos_cli.utils.dates import month_name, shift_month, start_of_month

__all__ = ("TrackDetailScreen",)


class TrackDetailScreen(NgkosBaseScreen):
    """Displays detailed analytics charts and editable transactions for a single track."""

    CSS = """
    TrackDetailScreen #title {
        margin-bottom: 0;
    }
    TrackDetailScreen #period-bar {
        height: 1;
        margin-bottom: 1;
        align-vertical: middle;
        overflow-x: auto;
        scrollbar-size-horizontal: 0;
    }
    TrackDetailScreen #period-bar Button {
        margin-right: 1;
    }
    TrackDetailScreen #period-bar .active {
        background: $boost;
        color: $accent;
        text-style: bold;
    }
    TrackDetailScreen #track-detail-table {
        height: auto;
        min-height: 8;
        max-height: 20;
    }
    TrackDetailScreen #track-detail-controls {
        height: 1;
        margin-bottom: 1;
        align-vertical: middle;
    }
    TrackDetailScreen #track-detail-controls Button {
        margin-right: 2;
    }
    """

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "escape_or_back", "Kembali", show=False),
        Binding("1", "set_period('12h')", "12 jam", show=False),
        Binding("2", "set_period('24h')", "24 jam", show=False),
        Binding("3", "set_period('7d')", "7 hari", show=False),
        Binding("4", "set_period('30d')", "30 hari", show=False),
        Binding("5", "set_period('month')", "Bulan ini", show=False),
        Binding("6", "set_period('3m')", "3 bln", show=False),
        Binding("7", "set_period('year')", "Tahun ini", show=False),
        Binding("8", "set_period('all')", "Semua", show=False),
        Binding("b", "shift_month(-1)", "Bulan lalu", show=False),
        Binding("n", "shift_month(1)", "Bulan depan", show=False),
        Binding("c", "cycle_category", "Kategori", show=False),
        Binding("e", "edit_tx", "Ubah transaksi", show=False),
        Binding("u", "edit_track", "Ubah track", show=False),
        Binding("d", "delete_track", "Hapus track", show=False),
        Binding("slash", "focus_search", "Cari", show=False),
    ]

    def __init__(self, track_id: int, *, period: TrackPeriod = "month") -> None:
        super().__init__()
        self._track_id = track_id
        self._period: TrackPeriod = period
        self._category_id: int | None = None
        self._category_options: list[tuple[int | None, str]] = [(None, "Semua")]
        self._is_deleted = False

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static(id="title")
            yield Static(id="subtitle")
            with Horizontal(id="period-bar"):
                for period in config.TRACK_PERIODS:
                    yield LabelButton(
                        TRACK_PERIOD_SHORT_LABELS[period],
                        id=f"period-{period}",
                        classes="chip",
                    )
            yield MonthNav()
            with VerticalScroll(id="scroll"):
                with Vertical(classes="card"):
                    yield Static("Ringkasan", classes="section-title")
                    yield Static(id="track-kpi")
                with Vertical(classes="card"):
                    yield Static("Tren Waktu", classes="section-title")
                    yield TrendBarChart(id="track-trend")
                with Vertical(classes="card"):
                    yield Static("Perbandingan Kategori", classes="section-title")
                    yield Static(id="track-category-bars")
                with Horizontal(id="track-detail-controls"):
                    yield LabelButton("Kategori: Semua (c)", id="cycle-category", classes="chip")
                yield Input(
                    placeholder="Cari catatan / akun... (/ untuk cari)",
                    id="search-bar",
                )
                yield Static(id="empty")
                yield DataTable(
                    id="track-detail-table",
                    cursor_type="row",
                    zebra_stripes=False,
                )
            with Horizontal(id="actions"):
                yield LabelButton("Ubah transaksi", id="edit-tx", classes="primary")
                yield LabelButton("Ubah track", id="edit-track")
                yield LabelButton("Hapus track", id="delete-track", classes="danger")
                yield LabelButton(messages.ACTION_BACK, id="back")
        yield Static(messages.TRACK_DETAIL_HINT, id="hint")

    def on_mount(self) -> None:
        table = self.query_one("#track-detail-table", DataTable)
        table.add_columns("Tanggal", "Akun", "Kategori", "Nominal", "Catatan")
        self.refresh_view()
        table.focus()

    def on_screen_resume(self) -> None:
        if self._is_deleted:
            return
        self.refresh_view()

    def on_month_nav_month_changed(self, event: MonthNav.MonthChanged) -> None:
        event.stop()
        if event.offset is None:
            self.ngkos.active_month = start_of_month(self.service.today())
        else:
            self.ngkos.active_month = shift_month(self.ngkos.active_month, event.offset)
        self.refresh_view()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "search-bar":
            self.refresh_view()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "search-bar":
            event.stop()
            self.query_one("#track-detail-table", DataTable).focus()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        event.stop()
        self.action_edit_tx()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        btn_id = event.button.id or ""
        if btn_id.startswith("period-"):
            target = btn_id.removeprefix("period-")
            if target in config.TRACK_PERIODS:
                self.action_set_period(target)  # type: ignore[arg-type]
        elif btn_id == "cycle-category":
            self.action_cycle_category()
        elif btn_id == "edit-tx":
            self.action_edit_tx()
        elif btn_id == "edit-track":
            self.action_edit_track()
        elif btn_id == "delete-track":
            self.action_delete_track()
        elif btn_id == "back":
            self.action_back()

    def _update_period_chips(self) -> None:
        for period in config.TRACK_PERIODS:
            btn = self.query_one(f"#period-{period}", LabelButton)
            btn.set_class(period == self._period, "active")
        month_nav = self.query_one(MonthNav)
        month_nav.display = self._period == "month"
        month_nav.set_month(self.ngkos.active_month)

    def refresh_view(self) -> None:
        """Reload track analytics, charts, category bars, and filtered transactions."""
        self._update_period_chips()
        query = self.query_one("#search-bar", Input).value.strip() or None
        try:
            detail = self.service.get_track_detail(
                self._track_id,
                period=self._period,
                reference_month=self.ngkos.active_month,
                category_id=self._category_id,
                search=query,
            )
        except (TrackNotFoundError, InvalidInputError):
            if not self._is_deleted:
                self._is_deleted = True
                self.app.pop_screen()
            return

        summary = detail.summary
        track = summary.track
        theme = self.active_theme
        success = theme.success or "green"
        error = theme.error or "red"
        primary = theme.primary or "cyan"
        muted = theme.variables.get("text-muted", "dim")
        dot_colors = resolve_track_dot_colors(theme)

        self.query_one("#title", Static).update(f"Track: {track.name}")
        period_text = (
            month_name(self.ngkos.active_month)
            if self._period == "month"
            else TRACK_PERIOD_LABELS[self._period]
        )
        subtitle_parts = [f"{len(summary.category_metrics)} kategori", period_text]
        if self._period in ("12h", "24h"):
            subtitle_parts.append(messages.TRACK_HOURLY_NOTE)
        if track.description:
            subtitle_parts.insert(0, track.description)
        self.query_one("#subtitle", Static).update(" · ".join(subtitle_parts))

        self._category_options = [
            (None, "Semua"),
            *((m.category_id, m.category_name) for m in summary.category_metrics),
        ]
        valid_ids = {opt_id for opt_id, _ in self._category_options}
        if self._category_id not in valid_ids:
            self._category_id = None
        selected_label = next(
            label for opt_id, label in self._category_options if opt_id == self._category_id
        )
        self.query_one("#cycle-category", LabelButton).label = f"Kategori: {selected_label} (c)"

        self.query_one("#track-kpi", Static).update(
            render_track_summary_grid(
                summary,
                detail.average_amount,
                detail.average_label,
                success_color=success,
                error_color=error,
                muted_color=muted,
            )
        )
        self.query_one("#track-trend", TrendBarChart).update_series(
            detail.time_series, summary.category_mode
        )
        self.query_one("#track-category-bars", Static).update(
            render_track_category_bars(
                summary.category_metrics,
                is_mixed=(summary.category_mode == "mixed"),
                dot_colors=dot_colors,
                muted_color=muted,
            )
        )

        table = self.query_one("#track-detail-table", DataTable)
        old_row = table.cursor_row
        table.clear()
        for tx in detail.transactions:
            cells = build_transaction_cells(
                tx,
                income_style=success,
                expense_style=error,
                transfer_style=primary,
            )
            table.add_row(*cells, key=str(tx.id))

        empty_widget = self.query_one("#empty", Static)
        has_txs = bool(detail.transactions)
        empty_widget.display = not has_txs
        if not has_txs:
            msg = (
                messages.TRACK_NO_TX_FILTER
                if (query or self._category_id is not None)
                else messages.TRACK_NO_TX
            )
            empty_widget.update(Text(msg))

        self.query_one("#edit-tx", Button).disabled = not has_txs
        if has_txs:
            table.move_cursor(row=min(old_row, len(detail.transactions) - 1))

    def _selected_tx_id(self) -> int | None:
        table = self.query_one("#track-detail-table", DataTable)
        if table.row_count == 0:
            return None
        row_key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        return None if row_key is None else int(row_key)

    def action_set_period(self, period: TrackPeriod) -> None:
        self._period = period
        self.refresh_view()

    def action_shift_month(self, offset: int) -> None:
        if self._period != "month":
            return
        self.ngkos.active_month = shift_month(self.ngkos.active_month, offset)
        self.refresh_view()

    def action_cycle_category(self) -> None:
        if len(self._category_options) <= 1:
            return
        ids = [opt_id for opt_id, _ in self._category_options]
        try:
            idx = ids.index(self._category_id)
            self._category_id = ids[(idx + 1) % len(ids)]
        except ValueError:
            self._category_id = None
        self.refresh_view()

    def action_focus_search(self) -> None:
        self.query_one("#search-bar", Input).focus()

    def action_escape_or_back(self) -> None:
        search_input = self.query_one("#search-bar", Input)
        if search_input.has_focus:
            if search_input.value:
                search_input.value = ""
            self.query_one("#track-detail-table", DataTable).focus()
            return
        self.action_back()

    def action_edit_tx(self) -> None:
        tx_id = self._selected_tx_id()
        if tx_id is None:
            self.notify("Tidak ada transaksi yang dipilih.", severity="warning")
            return
        tx = self.service.get_transaction(tx_id)
        self.ngkos.open_transaction_form(tx.type, initial=tx, on_saved=self.refresh_view)

    def action_edit_track(self) -> None:
        track = self.service.get_track(self._track_id)

        def on_saved(saved: Track | None) -> None:
            if saved is None:
                return
            self.refresh_view()
            self.notify(messages.NOTIFY_TRACK_UPDATED.format(name=saved.name))

        self.app.push_screen(TrackFormScreen(self.service, initial=track), on_saved)

    def action_delete_track(self) -> None:
        track = self.service.get_track(self._track_id)

        def on_confirmed(accepted: bool | None) -> None:
            if not accepted:
                return
            try:
                deleted = self.service.delete_track(track.id)
            except NgkosError as err:
                self.notify(str(err), severity="error")
                return
            self._is_deleted = True
            self.app.pop_screen()
            self.notify(messages.NOTIFY_TRACK_DELETED.format(name=deleted.name))

        self.app.push_screen(
            ConfirmModal(messages.TRACK_DELETE_CONFIRM.format(name=track.name)),
            on_confirmed,
        )
