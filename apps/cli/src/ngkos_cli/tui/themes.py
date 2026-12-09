"""Minimalist dark theme and global stylesheet for the ngkos TUI."""

from __future__ import annotations

from typing import Final

from textual.theme import Theme

from ngkos_cli import config

DEFAULT_THEME: Final = Theme(
    name=config.DEFAULT_THEME_NAME,
    primary="#d7a65a",
    secondary="#8a8a8a",
    accent="#d7a65a",
    warning="#d7a65a",
    error="#d47a7a",
    success="#86a96b",
    foreground="#e2e2e2",
    background="#0f0f0f",
    surface="#171717",
    panel="#1d1d1d",
    boost="#242424",
    dark=True,
    variables={
        "text": "#e2e2e2",
        "text-muted": "#9a9a9a",
        "text-disabled": "#606060",
        "border": "#2a2a2a",
        "border-blurred": "#222222",
        "boost": "#242424",
        "block-cursor-background": "#242424",
        "block-cursor-foreground": "#e2e2e2",
        "block-cursor-text-style": "bold",
        "block-cursor-blurred-background": "#171717",
        "block-cursor-blurred-foreground": "#e2e2e2",
        "block-cursor-blurred-text-style": "none",
        "block-hover-background": "#1f1f1f",
        "scrollbar": "#2e2e2e",
        "scrollbar-hover": "#4a4a4a",
        "scrollbar-active": "#d7a65a",
        "scrollbar-background": "#0f0f0f",
        "scrollbar-background-hover": "#0f0f0f",
        "scrollbar-background-active": "#0f0f0f",
    },
)


CSS: Final = """
Screen {
    background: $background;
    padding: 1 3;
}
#title {
    color: $foreground;
    text-style: bold;
    height: auto;
    margin-bottom: 1;
}
#subtitle, #hint, #empty, #export-note {
    color: $text-muted;
}
#export-note {
    height: auto;
    margin-top: 1;
}
#subtitle {
    height: auto;
    margin-bottom: 1;
}
#hint {
    height: 2;
    margin-top: 1;
    border-top: solid $surface-lighten-1;
    padding-top: 0;
}
#menu, #content, #scroll, #form-scroll {
    height: 1fr;
}
#form-scroll {
    align: center top;
}
#menu {
    overflow-y: auto;
}
#filter-bar {
    height: 1;
    margin-bottom: 1;
    align-vertical: middle;
}
#filter-bar Button {
    margin-right: 2;
}
#plan-detail {
    height: auto;
    margin-bottom: 1;
    padding: 1 2;
    background: $surface;
    border: round $surface-lighten-1;
}
.card {
    height: auto;
    padding: 1 2;
    margin-bottom: 1;
    background: $surface;
    border: round $surface-lighten-1;
}
.section-title {
    color: $accent;
    text-style: bold;
    height: auto;
    margin-bottom: 1;
}
#account-balances, #summary, #category-breakdown, #budget-summary {
    height: auto;
    padding: 0;
}
#empty {
    height: auto;
    padding: 1 2;
    margin-bottom: 1;
    background: $surface;
    border: round $surface-lighten-1;
}
#search-bar {
    height: 3;
    width: 100%;
    margin-bottom: 1;
    padding: 0 1;
    border: round $surface-lighten-1;
    background: $surface;
}
#search-bar:focus {
    border: round $accent;
}
#form-box {
    width: 72;
    max-width: 100%;
    height: auto;
    padding: 1 2;
    background: $surface;
    border: round $surface-lighten-1;
}
#form-box Label {
    height: auto;
    color: $text-muted;
    margin-top: 1;
}
#form-box Label:first-of-type {
    margin-top: 0;
}
#form-box Input {
    height: 3;
    width: 100%;
    padding: 0 1;
    border: round $surface-lighten-1;
    background: $background;
}
#form-box Input:focus {
    border: round $accent;
}
#form-box Select > SelectCurrent {
    border: round $surface-lighten-1;
    background: $background;
    padding: 0 1;
}
#form-box Select:focus > SelectCurrent {
    border: round $accent;
}
#form-box Select > SelectOverlay {
    border: round $surface-lighten-1;
    background: $surface;
}
#error {
    color: $error;
    height: auto;
    margin-top: 1;
}
#status {
    height: auto;
    min-height: 1;
    margin-top: 1;
}
#buttons, #actions {
    height: 1;
    margin-top: 1;
    align-horizontal: right;
}
#actions {
    overflow-x: auto;
    scrollbar-size-horizontal: 0;
}
#buttons Button, #actions Button {
    margin-left: 2;
}
DataTable {
    height: 1fr;
    background: $surface;
    color: $foreground;
    border: round $surface-lighten-1;
    padding: 0 1;
    background-tint: transparent;
}
DataTable:focus {
    border: round $accent;
    background-tint: transparent;
}
DataTable > .datatable--header, DataTable:focus > .datatable--header {
    background: $surface;
    background-tint: transparent;
    color: $accent;
    text-style: bold;
}
DataTable > .datatable--cursor {
    background: $panel;
    color: $foreground;
}
DataTable:focus > .datatable--cursor {
    background: $boost;
    color: $foreground;
    text-style: bold;
}
DataTable > .datatable--hover {
    background: $panel;
}
"""
