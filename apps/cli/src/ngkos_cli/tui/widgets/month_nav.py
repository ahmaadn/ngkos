"""Reusable month navigation bar widget."""

from __future__ import annotations

from datetime import date

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Button, Static

from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.utils.dates import month_name


class MonthNav(Widget):
    """Horizontal month selector with previous, next, and jump-to-current controls.

    Emits:
        MonthChanged: Posted when the user clicks previous, next, or current month.
    """

    DEFAULT_CSS = """
    MonthNav {
        height: 1;
        width: auto;
        margin-bottom: 1;
    }
    MonthNav #month-nav {
        height: 1;
        width: auto;
        align-vertical: middle;
    }
    MonthNav #month-label {
        width: auto;
        min-width: 16;
        padding: 0 1;
        text-align: center;
        text-style: bold;
        color: $foreground;
    }
    MonthNav #current-month {
        margin-left: 2;
    }
    """

    class MonthChanged(Message):
        """Posted when a month navigation button is pressed.

        Attributes:
            offset: Month offset (``-1`` or ``1``), or ``None`` to jump to the current month.
        """

        def __init__(self, offset: int | None) -> None:
            super().__init__()
            self.offset = offset

    def compose(self) -> ComposeResult:
        with Horizontal(id="month-nav"):
            yield LabelButton("‹", id="prev-month", classes="chip")
            yield Static(id="month-label")
            yield LabelButton("›", id="next-month", classes="chip")
            yield LabelButton("Bulan ini", id="current-month", classes="chip")

    def set_month(self, month: date) -> None:
        """Update the displayed month label."""
        self.query_one("#month-label", Static).update(month_name(month))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        btn_id = event.button.id
        if btn_id == "prev-month":
            self.post_message(self.MonthChanged(-1))
        elif btn_id == "next-month":
            self.post_message(self.MonthChanged(1))
        elif btn_id == "current-month":
            self.post_message(self.MonthChanged(None))
