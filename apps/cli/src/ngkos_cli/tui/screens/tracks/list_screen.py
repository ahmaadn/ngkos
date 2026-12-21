"""Responsive card-grid screen for browsing and managing transaction tracks."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Grid, Horizontal, Vertical, VerticalScroll
from textual.events import Resize
from textual.widgets import Button, Static

from ngkos_cli import config
from ngkos_cli.cli.render import TRACK_PERIOD_SHORT_LABELS
from ngkos_cli.config import TrackPeriod
from ngkos_cli.domain.models import Track
from ngkos_cli.exceptions import NgkosError
from ngkos_cli.tui import messages
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.screens.confirm import ConfirmModal
from ngkos_cli.tui.screens.tracks.detail import TrackDetailScreen
from ngkos_cli.tui.screens.tracks.forms import TrackFormScreen
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.tui.widgets.month_nav import MonthNav
from ngkos_cli.tui.widgets.track_card import TrackCard
from ngkos_cli.utils.dates import shift_month, start_of_month

__all__ = ("TracksScreen",)


def _grid_columns_for_width(width: int) -> int:
    """Choose responsive card grid columns for terminal width."""
    if width >= 132:
        return 3
    if width >= 88:
        return 2
    return 1


class TracksScreen(NgkosBaseScreen):
    """Card-grid overview of transaction tracks with period filter and trend deltas."""

    CSS = """
    TracksScreen #title {
        margin-bottom: 0;
    }
    TracksScreen #tracks-toolbar {
        height: 1;
        margin-bottom: 1;
        align-vertical: middle;
        overflow-x: auto;
        scrollbar-size-horizontal: 0;
    }
    TracksScreen #tracks-toolbar Button {
        margin-right: 1;
    }
    TracksScreen #tracks-toolbar .spacer {
        width: 1fr;
    }
    TracksScreen #tracks-toolbar .active {
        background: $boost;
        color: $accent;
        text-style: bold;
    }
    TracksScreen #tracks-grid {
        height: auto;
        grid-rows: auto;
        grid-gutter: 1 2;
    }
    TracksScreen #empty-actions {
        height: 1;
        margin-top: 1;
    }
    """

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "back", "Kembali", show=False),
        Binding("a", "add_track", "Tambah", show=False),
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
        Binding("t", "current_month", "Bulan ini", show=False),
        Binding("left", "move_focus(-1)", "", show=False),
        Binding("right", "move_focus(1)", "", show=False),
        Binding("up", "move_focus_vertical(-1)", "", show=False),
        Binding("down", "move_focus_vertical(1)", "", show=False),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._period: TrackPeriod = "month"
        self._columns = 2

    def compose(self) -> ComposeResult:
        with Vertical(id="content"):
            yield Static(messages.TRACK_TITLE, id="title")
            yield Static(messages.TRACK_SUBTITLE, id="subtitle")
            with Horizontal(id="tracks-toolbar"):
                for period in config.TRACK_PERIODS:
                    yield LabelButton(
                        TRACK_PERIOD_SHORT_LABELS[period],
                        id=f"period-{period}",
                        classes="chip",
                    )
                yield Static("", classes="spacer")
                yield LabelButton(
                    f"{messages.TRACK_ADD_BUTTON} (a)",
                    id="add-track",
                    classes="primary",
                )
            yield MonthNav()
            with VerticalScroll(id="scroll"):
                with Vertical(id="empty-card", classes="card"):
                    yield Static(Text(messages.TRACK_EMPTY), id="empty-text")
                    with Horizontal(id="empty-actions"):
                        yield LabelButton(
                            messages.TRACK_ADD_BUTTON,
                            id="empty-add-track",
                            classes="primary",
                        )
                yield Grid(id="tracks-grid")
        yield Static(messages.TRACK_LIST_HINT, id="hint")

    async def on_mount(self) -> None:
        self._columns = _grid_columns_for_width(self.app.size.width)
        self._apply_grid_columns()
        await self.refresh_view()

    def on_resize(self, event: Resize) -> None:
        new_cols = _grid_columns_for_width(event.size.width)
        if new_cols != self._columns:
            self._columns = new_cols
            self._apply_grid_columns()

    async def on_screen_resume(self) -> None:
        await self.refresh_view()

    def _apply_grid_columns(self) -> None:
        grid = self.query_one("#tracks-grid", Grid)
        grid.styles.grid_size_columns = self._columns

    def _update_period_controls(self) -> None:
        for period in config.TRACK_PERIODS:
            btn = self.query_one(f"#period-{period}", LabelButton)
            btn.set_class(period == self._period, "active")
        month_nav = self.query_one(MonthNav)
        month_nav.display = self._period == "month"
        month_nav.set_month(self.ngkos.active_month)
        subtitle = messages.TRACK_SUBTITLE
        if self._period in ("12h", "24h"):
            subtitle = f"{subtitle} ({messages.TRACK_HOURLY_NOTE})"
        self.query_one("#subtitle", Static).update(subtitle)

    async def refresh_view(self) -> None:
        """Reload track summaries and rebuild the responsive card grid."""
        self._update_period_controls()
        summaries = self.service.list_track_summaries(
            period=self._period,
            reference_month=self.ngkos.active_month,
        )

        empty_card = self.query_one("#empty-card", Vertical)
        grid = self.query_one("#tracks-grid", Grid)
        await grid.remove_children()

        if not summaries:
            empty_card.display = True
            grid.display = False
            self.query_one("#empty-add-track", LabelButton).focus()
            return

        empty_card.display = False
        grid.display = True
        self._apply_grid_columns()
        theme = self.active_theme
        cards = [TrackCard(summary, theme) for summary in summaries]
        await grid.mount(*cards)
        cards[0].focus()

    async def on_month_nav_month_changed(self, event: MonthNav.MonthChanged) -> None:
        event.stop()
        if event.offset is None:
            await self.action_current_month()
        else:
            await self.action_shift_month(event.offset)

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        btn_id = event.button.id or ""
        if btn_id.startswith("period-"):
            target = btn_id.removeprefix("period-")
            if target in config.TRACK_PERIODS:
                await self.action_set_period(target)  # type: ignore[arg-type]
        elif btn_id in ("add-track", "empty-add-track"):
            self.action_add_track()

    def on_track_card_opened(self, event: TrackCard.Opened) -> None:
        event.stop()
        self.app.push_screen(TrackDetailScreen(event.track_id, period=self._period))

    def on_track_card_edit_requested(self, event: TrackCard.EditRequested) -> None:
        event.stop()
        self._edit_track(event.track_id)

    def on_track_card_delete_requested(self, event: TrackCard.DeleteRequested) -> None:
        event.stop()
        self._delete_track(event.track_id)

    async def action_set_period(self, period: TrackPeriod) -> None:
        self._period = period
        await self.refresh_view()

    async def action_shift_month(self, offset: int) -> None:
        if self._period != "month":
            return
        self.ngkos.active_month = shift_month(self.ngkos.active_month, offset)
        await self.refresh_view()

    async def action_current_month(self) -> None:
        if self._period != "month":
            return
        self.ngkos.active_month = start_of_month(self.service.today())
        await self.refresh_view()

    def action_move_focus(self, delta: int) -> None:
        cards = list(self.query(TrackCard))
        if not cards:
            return
        focused = self.focused
        if isinstance(focused, TrackCard):
            idx = cards.index(focused)
            cards[(idx + delta) % len(cards)].focus()
        else:
            cards[0].focus()

    def action_move_focus_vertical(self, row_delta: int) -> None:
        self.action_move_focus(row_delta * self._columns)

    def action_add_track(self) -> None:
        def on_saved(saved: Track | None) -> None:
            if saved is None:
                return
            self.notify(messages.NOTIFY_TRACK_CREATED.format(name=saved.name))

        self.app.push_screen(TrackFormScreen(self.service), on_saved)

    def _edit_track(self, track_id: int) -> None:
        track = self.service.get_track(track_id)

        def on_saved(saved: Track | None) -> None:
            if saved is None:
                return
            self.notify(messages.NOTIFY_TRACK_UPDATED.format(name=saved.name))

        self.app.push_screen(TrackFormScreen(self.service, initial=track), on_saved)

    def _delete_track(self, track_id: int) -> None:
        track = self.service.get_track(track_id)

        def on_confirmed(accepted: bool | None) -> None:
            if not accepted:
                return
            try:
                deleted = self.service.delete_track(track.id)
            except NgkosError as err:
                self.notify(str(err), severity="error")
                return
            self.notify(messages.NOTIFY_TRACK_DELETED.format(name=deleted.name))

        self.app.push_screen(
            ConfirmModal(messages.TRACK_DELETE_CONFIRM.format(name=track.name)),
            on_confirmed,
        )
