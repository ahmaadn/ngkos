"""Minimalist custom Textual widgets."""

from __future__ import annotations

from typing import TYPE_CHECKING

from textual.widgets import Button

if TYPE_CHECKING:
    from textual.geometry import Size

__all__ = ("LabelButton",)


class LabelButton(Button):
    """Flat, borderless, single-line button styled to look like plain text."""

    def on_mount(self) -> None:
        self.styles.line_pad = 0

    def get_content_width(self, container: Size, viewport: Size) -> int:
        return max(0, super().get_content_width(container, viewport) - 2)
