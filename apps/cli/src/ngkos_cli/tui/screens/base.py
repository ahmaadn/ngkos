"""Base screen class shared across all ngkos TUI screens."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from textual.binding import Binding
from textual.screen import Screen
from textual.theme import Theme

from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.tui import themes

if TYPE_CHECKING:
    from ngkos_cli.tui.app import NgkosApp


class NgkosBaseScreen(Screen[None]):
    """Common base screen exposing app state, service access, and global exit."""

    BINDINGS = [Binding("q", "exit_app", "Keluar", show=False)]  # noqa: RUF012

    @property
    def ngkos(self) -> NgkosApp:
        """Return the typed parent `NgkosApp` instance."""
        return cast("NgkosApp", self.app)

    @property
    def service(self) -> ServiceNgkos:
        """Return the shared application service."""
        return self.ngkos.service

    @property
    def active_theme(self) -> Theme:
        """Return the active Textual theme object."""
        return self.ngkos.get_theme(self.ngkos.theme) or themes.DEFAULT_THEME

    def action_back(self) -> None:
        """Return to the previous screen."""
        self.app.pop_screen()

    def action_exit_app(self) -> None:
        """Exit the TUI application."""
        self.app.exit()
