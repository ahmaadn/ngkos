"""Data export screen supporting CSV, XLSX, and JSON outputs."""

from __future__ import annotations

from pathlib import Path

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Input, Label, Select, Static

from ngkos_cli.exceptions import NgkosError
from ngkos_cli.services.export import export_transactions
from ngkos_cli.tui.screens.base import NgkosBaseScreen
from ngkos_cli.tui.widgets.label_button import LabelButton
from ngkos_cli.utils.dates import end_of_month, month_name, start_of_month


class ExportScreen(NgkosBaseScreen):
    """Export active-month or full transaction history to CSV, XLSX, or JSON."""

    BINDINGS = [Binding("escape", "back", "Kembali", show=False)]  # noqa: RUF012

    def compose(self) -> ComposeResult:
        active_label = month_name(self.ngkos.active_month)
        scope_options = [
            (f"Bulan aktif ({active_label})", "month"),
            ("Semua transaksi", "all"),
        ]
        format_options = [
            ("CSV (.csv)", "csv"),
            ("Excel (.xlsx)", "xlsx"),
            ("JSON (.json)", "json"),
        ]
        yield Static("Ekspor Data", id="title")
        with VerticalScroll(id="form-scroll"), Vertical(id="form-box"):
            yield Label("Format")
            yield Select(format_options, value="csv", allow_blank=False, id="format")
            yield Label("Cakupan")
            yield Select(scope_options, value="month", allow_blank=False, id="scope")
            yield Label("Nama file")
            yield Input(value=self._default_path("month", "csv"), id="path")
            yield Static(
                "Path relatif disimpan di folder kerja. File yang ada akan ditimpa.",
                id="export-note",
            )
            yield Static("", id="status")
            with Horizontal(id="buttons"):
                yield LabelButton("Ekspor", id="export", classes="primary")
                yield LabelButton("Kembali", id="back")
        yield Static("enter pada nama file: ekspor · esc kembali · q keluar", id="hint")

    def on_mount(self) -> None:
        self.query_one("#format", Select).focus()

    def _default_path(self, scope: str, fmt: str) -> str:
        if scope == "month":
            return f"ngkos-{self.ngkos.active_month:%Y-%m}.{fmt}"
        return f"ngkos-semua.{fmt}"

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id not in ("scope", "format"):
            return
        event.stop()
        scope_val = self.query_one("#scope", Select).value
        fmt_val = self.query_one("#format", Select).value
        if scope_val in ("month", "all") and fmt_val in ("csv", "xlsx", "json"):
            self.query_one("#path", Input).value = self._default_path(str(scope_val), str(fmt_val))
            self.query_one("#status", Static).update("")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        if event.input.id == "path":
            self._run_export()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if event.button.id == "export":
            self._run_export()
        elif event.button.id == "back":
            self.action_back()

    def _run_export(self) -> None:
        raw_path = self.query_one("#path", Input).value.strip()
        status = self.query_one("#status", Static)
        if not raw_path:
            status.update(Text("Nama file tidak boleh kosong.", style="bold"))
            self.query_one("#path", Input).focus()
            return

        scope_val = self.query_one("#scope", Select).value
        fmt_val = self.query_one("#format", Select).value
        if scope_val not in ("month", "all") or fmt_val not in ("csv", "xlsx", "json"):
            status.update(Text("Pilih format dan cakupan ekspor.", style="bold"))
            return

        try:
            if scope_val == "month":
                first_day = start_of_month(self.ngkos.active_month)
                items = self.service.list_transactions(
                    date_from=first_day,
                    date_to=end_of_month(first_day),
                    include_children=True,
                )
            else:
                items = self.service.list_transactions(include_children=True)
            _, written_path, _ = export_transactions(
                items,
                fmt=str(fmt_val),
                output_path=Path(raw_path),
                force=True,
            )
        except (OSError, ValueError, RuntimeError, NgkosError) as err:
            status.update(Text(f"Gagal mengekspor: {err}", style="bold"))
            return

        status.update(Text(f"{len(items)} transaksi diekspor ke {written_path}", style="bold"))
