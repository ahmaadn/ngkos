"""Flat, borderless, single-line button widget with optional semantic variants."""

from textual.geometry import Size
from textual.widgets import Button


class LabelButton(Button):
    """Flat, borderless, single-line button styled to look like clean interactive text.

    Supports optional CSS classes:
        - ``primary``: Accent-colored action button (e.g., Save, Add).
        - ``danger``: Destructive action button (e.g., Delete, Reset).
        - ``chip``: Subtle pill-like surface button for filters and navigation.
    """

    DEFAULT_CSS = """
    LabelButton {
        width: auto;
        min-width: 0;
        height: 1;
        min-height: 1;
        padding: 0 1;
        border: none;
        background: transparent;
        color: $foreground;
        text-style: none;
        text-align: left;
        content-align: left middle;
        background-tint: transparent;
    }
    LabelButton.-style-default, LabelButton.-style-flat {
        border: none;
        background: transparent;
        color: $foreground;
        text-style: none;
    }
    LabelButton:hover, LabelButton.-style-default:hover, LabelButton.-style-flat:hover {
        border: none;
        background: $panel;
        color: $accent;
    }
    LabelButton:focus, LabelButton.-style-default:focus, LabelButton.-style-flat:focus {
        border: none;
        background: $boost;
        background-tint: transparent;
        color: $accent;
        text-style: bold;
    }
    LabelButton.-active, LabelButton.-style-default.-active, LabelButton.-style-flat.-active {
        border: none;
        background: $boost;
        tint: transparent;
        color: $accent;
        text-style: bold;
    }
    LabelButton.primary, LabelButton.primary.-style-default {
        color: $accent;
        text-style: bold;
    }
    LabelButton.primary:hover, LabelButton.primary:focus {
        background: $boost;
        color: $accent;
        text-style: bold;
    }
    LabelButton.danger, LabelButton.danger.-style-default {
        color: $error;
    }
    LabelButton.danger:hover, LabelButton.danger:focus {
        background: $boost;
        color: $error;
        text-style: bold;
    }
    LabelButton.chip, LabelButton.chip.-style-default {
        background: $surface;
        color: $text-muted;
    }
    LabelButton.chip:hover, LabelButton.chip:focus {
        background: $boost;
        color: $accent;
        text-style: bold;
    }
    LabelButton:disabled {
        background: transparent;
        color: $text-disabled;
        text-opacity: 1;
    }
    """

    def on_mount(self) -> None:
        self.styles.line_pad = 0

    def get_content_width(self, container: Size, viewport: Size) -> int:
        return max(0, super().get_content_width(container, viewport) - 2)
