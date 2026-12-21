"""Reusable analytics card widget representing a transaction track."""

from __future__ import annotations

from rich.table import Table
from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.message import Message
from textual.theme import Theme
from textual.widget import Widget
from textual.widgets import Button, Static

from ngkos_cli import config
from ngkos_cli.cli.render import format_track_headline, format_trend_text
from ngkos_cli.domain.models import TrackCardSummary
from ngkos_cli.tui import messages
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.utils.formatting import format_rupiah, format_signed_rupiah

__all__ = ("TrackCard", "resolve_track_dot_colors")


def resolve_track_dot_colors(theme: Theme) -> tuple[str, ...]:
    """Return high-contrast semantic dot colors derived from the active theme."""
    return (
        theme.accent or "yellow",
        theme.success or "green",
        theme.error or "red",
        "bright_cyan",
        "bright_magenta",
        "bright_blue",
    )


class TrackCard(Widget, can_focus=True):
    """Focusable summary card displaying a track's metric, trend, and category breakdown.

    Emits:
        Opened: Posted when the user activates the card or presses "Buka detail".
        EditRequested: Posted when the user clicks "Ubah" or presses ``e``.
        DeleteRequested: Posted when the user clicks "Hapus" or presses ``d``.
    """

    DEFAULT_CSS = """
    TrackCard {
        height: auto;
        padding: 1 2;
        background: $surface;
        border: round $surface-lighten-1;
    }
    TrackCard:hover {
        border: round $secondary;
    }
    TrackCard:focus {
        border: round $accent;
        background: $panel;
    }
    TrackCard .track-card-title {
        color: $foreground;
        text-style: bold;
        height: auto;
    }
    TrackCard .track-card-subtitle {
        color: $text-muted;
        height: auto;
        margin-bottom: 1;
    }
    TrackCard .track-card-metric {
        height: auto;
    }
    TrackCard .track-card-mixed {
        color: $text-muted;
        height: auto;
    }
    TrackCard .track-card-breakdown {
        height: auto;
        margin-top: 1;
        margin-bottom: 1;
    }
    TrackCard .track-card-footer {
        height: auto;
        border-top: solid $surface-lighten-1;
        padding-top: 0;
        align-vertical: middle;
    }
    TrackCard .track-card-footer .spacer {
        width: 1fr;
    }
    TrackCard .track-card-footer Button {
        margin-left: 1;
    }
    TrackCard .track-card-footer .open-btn {
        margin-left: 0;
    }
    """

    BINDINGS = [  # noqa: RUF012
        Binding("enter", "open_track", "Buka", show=False),
        Binding("e", "edit_track", "Ubah", show=False),
        Binding("d", "delete_track", "Hapus", show=False),
    ]

    class Opened(Message):
        """Posted when the user opens a track card's detail view."""

        def __init__(self, track_id: int) -> None:
            super().__init__()
            self.track_id = track_id

    class EditRequested(Message):
        """Posted when the user requests editing a track."""

        def __init__(self, track_id: int) -> None:
            super().__init__()
            self.track_id = track_id

    class DeleteRequested(Message):
        """Posted when the user requests deleting a track."""

        def __init__(self, track_id: int) -> None:
            super().__init__()
            self.track_id = track_id

    def __init__(self, summary: TrackCardSummary, theme: Theme, *, id: str | None = None) -> None:
        super().__init__(id=id)
        self._summary = summary
        self._theme = theme

    @property
    def track_id(self) -> int:
        """Return the ID of the track displayed by this card."""
        return self._summary.track.id

    def compose(self) -> ComposeResult:
        summary = self._summary
        track = summary.track
        theme = self._theme
        success = theme.success or "green"
        error = theme.error or "red"
        muted = theme.variables.get("text-muted", "dim")
        dot_colors = resolve_track_dot_colors(theme)

        cat_count = len(summary.category_metrics)
        subtitle_parts: list[str] = []
        if track.description:
            subtitle_parts.append(track.description)
        subtitle_parts.append(f"{cat_count} kategori")

        yield Static(track.name, classes="track-card-title", markup=False)
        yield Static(" · ".join(subtitle_parts), classes="track-card-subtitle", markup=False)

        metric_line = format_track_headline(
            summary.headline_amount,
            summary.category_mode,
            success_color=success,
            error_color=error,
            muted_color=muted,
        )
        metric_line.append(f"   {summary.transaction_count} trx", style=muted)
        metric_line.append("   ")
        metric_line.append_text(
            format_trend_text(
                summary.trend_percent,
                summary.category_mode,
                success_color=success,
                error_color=error,
                muted_color=muted,
            )
        )
        yield Static(metric_line, classes="track-card-metric")

        if summary.category_mode == "mixed":
            mixed_line = Text("Masuk ", style=muted)
            mixed_line.append(format_rupiah(summary.total_income), style=success)
            mixed_line.append(" · Keluar ", style=muted)
            mixed_line.append(format_rupiah(summary.total_expense), style=error)
            yield Static(mixed_line, classes="track-card-mixed")

        yield Static(
            self._build_breakdown_renderable(dot_colors, muted),
            classes="track-card-breakdown",
        )

        with Horizontal(classes="track-card-footer"):
            yield LabelButton(messages.TRACK_OPEN_BUTTON, classes="primary open-btn")
            yield Static("", classes="spacer")
            yield LabelButton(messages.TRACK_EDIT_BUTTON, classes="edit-btn")
            yield LabelButton(messages.TRACK_DELETE_BUTTON, classes="danger delete-btn")

    def _build_breakdown_renderable(self, dot_colors: tuple[str, ...], muted: str) -> Table | Text:
        metrics = self._summary.category_metrics
        if not metrics:
            return Text(messages.TRACK_NO_CATEGORIES, style=muted)

        is_mixed = self._summary.category_mode == "mixed"
        grid = Table.grid(padding=(0, 1), expand=True)
        grid.add_column(no_wrap=True, width=2)
        grid.add_column(ratio=1, no_wrap=True, overflow="ellipsis")
        grid.add_column(justify="right", no_wrap=True)

        limit = config.TRACK_MAX_CARD_CATEGORIES
        for item in metrics[:limit]:
            color = dot_colors[item.color_slot % len(dot_colors)]
            name_text = Text(item.category_name)
            if not item.is_active:
                name_text.append(" (off)", style=muted)
            amount_str = (
                format_signed_rupiah(item.total_amount, item.category_type)
                if is_mixed
                else format_rupiah(item.total_amount)
            )
            grid.add_row(
                Text("●", style=color),
                name_text,
                Text(amount_str, style=muted if item.total_amount == 0 else ""),
            )

        remaining = len(metrics) - limit
        if remaining > 0:
            grid.add_row(Text(""), Text(f"+{remaining} kategori lainnya", style=muted), Text(""))
        return grid

    def action_open_track(self) -> None:
        self.post_message(self.Opened(self.track_id))

    def action_edit_track(self) -> None:
        self.post_message(self.EditRequested(self.track_id))

    def action_delete_track(self) -> None:
        self.post_message(self.DeleteRequested(self.track_id))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        classes = event.button.classes
        if "open-btn" in classes:
            self.action_open_track()
        elif "edit-btn" in classes:
            self.action_edit_track()
        elif "delete-btn" in classes:
            self.action_delete_track()
