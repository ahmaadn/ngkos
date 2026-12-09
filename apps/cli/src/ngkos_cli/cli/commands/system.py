"""System CLI commands: tui, location, reset."""

from __future__ import annotations

import click

from ngkos_cli import config
from ngkos_cli.cli.context import (
    confirm_destructive,
    console,
    emit_json,
    execute,
    get_state,
    launch_tui,
)
from ngkos_cli.services.transactions import ServiceNgkos

__all__ = ("register_system_commands",)


@click.command(name=config.CMD_TUI)
@click.pass_context
def cmd_tui(ctx: click.Context) -> None:
    """Buka aplikasi TUI interaktif."""
    state = get_state(ctx)
    execute(state, lambda: launch_tui(state.get_service()))


@click.command(name=config.CMD_LOCATION)
@click.pass_context
def cmd_location(ctx: click.Context) -> None:
    """Tampilkan lokasi file database SQLite yang digunakan."""
    state = get_state(ctx)
    resolved = ServiceNgkos.resolve_db_path(state.db_path)
    if state.json_output:
        emit_json({"db_path": str(resolved)})
    else:
        click.echo(str(resolved))


@click.command(name=config.CMD_RESET)
@click.option(
    "--force",
    "-f",
    is_flag=True,
    default=False,
    help="Reset semua data tanpa konfirmasi.",
)
@click.pass_context
def cmd_reset(ctx: click.Context, force: bool) -> None:
    """Reset seluruh data aplikasi kembali ke kondisi awal."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        confirmed = confirm_destructive(
            "Reset semua data? Semua transaksi, anggaran, tagihan, rencana, "
            "akun, dan kategori akan dihapus permanen.",
            force=force,
            state=state,
        )
        if not confirmed:
            return

        service.reset_all_data()
        if state.json_output:
            emit_json({"reset": True})
            return
        console().print("[green][OK][/green] Semua data berhasil direset.")

    execute(state, run)


def register_system_commands(root: click.Group) -> None:
    """Register system commands on the root CLI group."""
    root.add_command(cmd_tui)
    root.add_command(cmd_location)
    root.add_command(cmd_reset)
