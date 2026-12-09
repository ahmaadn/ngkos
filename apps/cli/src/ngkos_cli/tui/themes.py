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
    error="#c47a7a",
    success="#86a96b",
    foreground="#d8d8d8",
    background="#0f0f0f",
    surface="#161616",
    panel="#161616",
    boost="#1d1d1d",
    dark=True,
    variables={
        "text": "#d8d8d8",
        "text-muted": "#969696",
        "text-disabled": "#666666",
        "boost": "#1d1d1d",
        "block-cursor-background": "#1d1d1d",
        "block-cursor-foreground": "#d8d8d8",
        "block-cursor-text-style": "bold",
        "block-cursor-blurred-background": "#161616",
        "block-cursor-blurred-foreground": "#d8d8d8",
        "block-cursor-blurred-text-style": "none",
        "block-hover-background": "#1d1d1d",
    },
)


CSS: Final = """
Screen {
    background: $background;
    padding: 1 2;
}
#title {
    color: $foreground;
    text-style: bold;
    height: auto;
    margin-bottom: 1;
}
MenuScreen #title {
    margin-bottom: 0;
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
    height: 1;
}
#menu, #content, #scroll, #form-scroll {
    height: 1fr;
}
#menu {
    overflow-y: auto;
}
#month-nav, #filter-bar {
    height: 1;
    margin-bottom: 1;
    align-vertical: middle;
}
#filter-bar Button {
    margin-right: 3;
}
#plan-detail {
    height: auto;
    margin-bottom: 1;
}
#month-label {
    width: auto;
    margin: 0 1;
    text-style: bold;
}
#current-month {
    margin-left: 2;
}
#account-balances, #summary, #category-breakdown, #budget-summary {
    height: auto;
    padding: 0;
}
#summary, #category-breakdown, #budget-summary {
    margin-top: 2;
}
#empty {
    height: auto;
    margin-bottom: 1;
}
#search-bar {
    height: 3;
    width: 100%;
    margin-bottom: 1;
    padding: 0 1;
    border: solid $surface-lighten-1;
    background: $surface;
}
#search-bar:focus {
    border: solid $accent;
}
#form-box {
    width: 64;
    max-width: 100%;
    height: auto;
}
#form-box Label {
    height: auto;
    margin-top: 1;
}
#form-box Label:first-of-type {
    margin-top: 0;
}
#form-box Input {
    height: 3;
    width: 100%;
    padding: 0 1;
    border: solid $surface-lighten-1;
    background: $surface;
}
#form-box Input:focus {
    border: solid $accent;
}
#form-box Select > SelectCurrent {
    border: solid $surface-lighten-1;
    background: $surface;
    padding: 0 1;
}
#form-box Select:focus > SelectCurrent {
    border: solid $accent;
}
#form-box Select > SelectOverlay {
    border: solid $surface-lighten-1;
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
    text-align: right;
    content-align: right middle;
}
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
    border: none;
    background: $surface;
    overflow-y: auto;
}
#dialog #hint {
    margin-top: 1;
}
#message {
    height: auto;
}
Button {
    width: auto;
    min-width: 0;
    height: 1;
    min-height: 1;
    padding: 0;
    border: none;
    background: transparent;
    color: $foreground;
    text-style: none;
    text-align: left;
    content-align: left middle;
    background-tint: transparent;
}
Button.-style-default, Button.-style-flat {
    border: none;
    background: transparent;
    color: $foreground;
    text-style: none;
}
Button:hover, Button.-style-default:hover, Button.-style-flat:hover {
    border: none;
    background: transparent;
    color: $accent;
}
Button:focus, Button.-style-default:focus, Button.-style-flat:focus {
    border: none;
    background: $boost;
    background-tint: transparent;
    color: $accent;
    text-style: bold;
}
Button.-active, Button.-style-default.-active, Button.-style-flat.-active {
    border: none;
    background: transparent;
    tint: transparent;
    color: $accent;
    text-style: bold;
}
Button:disabled {
    background: transparent;
    color: $text-disabled;
    text-opacity: 1;
}
Button.menu {
    width: 100%;
}
DataTable {
    height: 1fr;
    background: transparent;
    color: $foreground;
    background-tint: transparent;
}
DataTable:focus {
    background-tint: transparent;
}
DataTable > .datatable--header, DataTable:focus > .datatable--header {
    background: transparent;
    background-tint: transparent;
    color: $text-muted;
    text-style: bold;
}
DataTable > .datatable--cursor {
    background: $surface;
    color: $foreground;
}
DataTable:focus > .datatable--cursor {
    background: $boost;
    color: $foreground;
    text-style: bold;
}
DataTable > .datatable--hover {
    background: $surface;
}
"""
