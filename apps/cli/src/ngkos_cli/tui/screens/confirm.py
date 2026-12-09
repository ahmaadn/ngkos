"""Minimalist confirmation modal dialog."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from ngkos_cli.tui.widgets import LabelButton


class ConfirmModal(ModalScreen[bool]):
    """Small confirmation dialog returning True on confirmation."""

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", "Batal", show=False),
        Binding("y", "confirm", "Ya", show=False),
        Binding("q", "app.quit", "Keluar", show=False),
    ]

    def __init__(self, prompt_message: str, confirm_label: str = "Hapus (y)") -> None:
        super().__init__()
        self._prompt_message = prompt_message
        self._confirm_label = confirm_label

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Static(Text(self._prompt_message), id="message")
            with Horizontal(id="buttons"):
                yield LabelButton(self._confirm_label, id="confirm-yes")
                yield LabelButton("Batal", id="confirm-no")
            yield Static("y setuju · esc batal", id="hint")

    def on_mount(self) -> None:
        self.query_one("#confirm-no", Button).focus()

    def action_confirm(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        self.dismiss(event.button.id == "confirm-yes")
