"""Backup CLI commands: create, list, restore."""

from __future__ import annotations

from pathlib import Path

import click
from rich.table import Table

from ngkos_cli import config
from ngkos_cli.cli.context import (
    confirm_destructive,
    console,
    emit_json,
    execute,
    get_state,
)
from ngkos_cli.domain.models import BackupRecord

__all__ = ("backup_app",)

_KIND_LABELS: dict[str, str] = {
    "auto": "otomatis",
    "manual": "manual",
    "migration": "migrasi",
}


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.1f} MB"


def _serialize_record(record: BackupRecord) -> dict[str, object]:
    return {
        "filename": record.filename,
        "path": str(record.path),
        "kind": record.kind,
        "created_at": record.created_at.isoformat(timespec="seconds"),
        "size_bytes": record.size_bytes,
    }


def _render_backup_list(records: list[BackupRecord], backup_dir: Path) -> None:
    out = console()
    if not records:
        out.print(f"[dim]Belum ada file cadangan di {backup_dir}.[/dim]")
        return

    table = Table(title=f"Daftar Cadangan ({backup_dir})", show_header=True)
    table.add_column("File", style="cyan")
    table.add_column("Jenis")
    table.add_column("Waktu")
    table.add_column("Ukuran", justify="right")

    for record in records:
        table.add_row(
            record.filename,
            _KIND_LABELS.get(record.kind, record.kind),
            record.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            _format_size(record.size_bytes),
        )
    out.print(table)


@click.group(
    name=config.CMD_BACKUP,
    invoke_without_command=True,
    help="Kelola cadangan database SQLite (otomatis & manual).",
)
@click.pass_context
def backup_app(ctx: click.Context) -> None:
    """Manage automatic and manual database backups."""
    if ctx.invoked_subcommand is None:
        ctx.invoke(cmd_backup_list)


@backup_app.command(name="create", help="Buat cadangan manual database saat ini.")
@click.option(
    "--out",
    "output_path",
    type=click.Path(path_type=Path),
    default=None,
    help="Path file tujuan cadangan (opsional).",
)
@click.pass_context
def cmd_backup_create(ctx: click.Context, output_path: Path | None) -> None:
    """Create a manual SQLite backup file."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        record = service.backups.create_backup(kind="manual", output_path=output_path)
        if state.json_output:
            emit_json(_serialize_record(record))
            return
        console().print(
            f"[green][OK][/green] Cadangan dibuat: [cyan]{record.path}[/cyan] "
            f"({_format_size(record.size_bytes)})"
        )

    execute(state, run)


@backup_app.command(name="list", help="Tampilkan daftar file cadangan yang tersedia.")
@click.pass_context
def cmd_backup_list(ctx: click.Context) -> None:
    """List available database backup files."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        backup_dir = service.backups.resolve_backup_dir()
        records = service.backups.list_backups()
        if state.json_output:
            emit_json(
                {
                    "backup_dir": str(backup_dir),
                    "backups": [_serialize_record(record) for record in records],
                }
            )
            return
        _render_backup_list(records, backup_dir)

    execute(state, run)


@backup_app.command(name="restore", help="Pulihkan database dari file cadangan.")
@click.argument("backup_file", type=str)
@click.option(
    "--force",
    "-f",
    is_flag=True,
    default=False,
    help="Pulihkan tanpa konfirmasi.",
)
@click.pass_context
def cmd_backup_restore(ctx: click.Context, backup_file: str, force: bool) -> None:
    """Restore database contents from a backup file."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        confirmed = confirm_destructive(
            f"Pulihkan database dari '{backup_file}'? "
            "Data saat ini akan diganti (cadangan pengaman akan dibuat lebih dulu).",
            force=force,
            state=state,
        )
        if not confirmed:
            return

        record = service.backups.restore_backup(backup_file)
        if state.json_output:
            emit_json({"restored": True, "backup": _serialize_record(record)})
            return
        console().print(
            f"[green][OK][/green] Database berhasil dipulihkan dari [cyan]{record.filename}[/cyan]."
        )

    execute(state, run)
