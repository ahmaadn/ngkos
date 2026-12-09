"""Minimalist confirmation modal dialog."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from ngkos_cli.tui import messages
from ngkos_cli.tui.widgets.label_button import LabelButton


class ConfirmModal(ModalScreen[bool]):
    """Small confirmation dialog returning True on confirmation."""

    CSS = """
    ConfirmModal {
        align: center middle;
        background: $background 85%;
    }
    #dialog {
        width: 60;
        max-width: 100%;
        max-height: 100%;
        height: auto;
        padding: 1 2;
        border: round $error;
        background: $surface;
        overflow-y: auto;
    }
    #dialog #hint {
        margin-top: 1;
    }
    #message {
        height: auto;
    }
    """

    BINDINGS = [  # noqa: RUF012
        Binding("escape", "cancel", messages.CONFIRM_BINDING_CANCEL, show=False),
        Binding("y", "confirm", messages.CONFIRM_BINDING_YES, show=False),
        Binding("q", "app.quit", messages.CONFIRM_BINDING_QUIT, show=False),
    ]

    def __init__(
        self, prompt_message: str, confirm_label: str = messages.ACTION_DELETE_CONFIRM
    ) -> None:
        super().__init__()
        self._prompt_message = prompt_message
        self._confirm_label = confirm_label

    def compose(self) -> ComposeResult:
        with Vertical(id="dialog"):
            yield Static(Text(self._prompt_message), id="message")
            with Horizontal(id="buttons"):
                yield LabelButton(self._confirm_label, id="confirm-yes", classes="danger")
                yield LabelButton(messages.ACTION_CANCEL, id="confirm-no")
            yield Static(messages.CONFIRM_HINT, id="hint")

    def on_mount(self) -> None:
        self.query_one("#confirm-no", Button).focus()

    def action_confirm(self) -> None:
        self.dismiss(True)

    def action_cancel(self) -> None:
        self.dismiss(False)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        self.dismiss(event.button.id == "confirm-yes")
