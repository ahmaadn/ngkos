"""Export CLI command."""

from __future__ import annotations

from pathlib import Path

import click

from ngkos_cli import config
from ngkos_cli.cli.context import console, emit_json, execute, get_state
from ngkos_cli.exceptions import InvalidInputError

__all__ = ("cmd_export",)


@click.command(name=config.CMD_EXPORT)
@click.option(
    "-o",
    "--output",
    type=click.Path(path_type=Path),
    default=None,
    help="Path file output.",
)
@click.option(
    "-f",
    "--format",
    "fmt",
    default=None,
    help="Format output: csv, xlsx, atau json.",
)
@click.option("--limit", "-n", type=int, default=None, help="Batasi jumlah transaksi.")
@click.option("--from", "date_from", default=None, help="Tanggal awal (YYYY-MM-DD).")
@click.option("--to", "date_to", default=None, help="Tanggal akhir (YYYY-MM-DD).")
@click.option("--cari", "--search", "search", default=None, help="Filter teks pencarian.")
@click.option("-c", "--category", default=None, help="Filter kategori.")
@click.option("-a", "--account", default=None, help="Filter akun.")
@click.option("-m", "--month", default=None, help="Filter satu bulan (YYYY-MM).")
@click.option(
    "--force",
    is_flag=True,
    default=False,
    help="Timpa file output jika sudah ada.",
)
@click.pass_context
def cmd_export(
    ctx: click.Context,
    output: Path | None,
    fmt: str | None,
    limit: int | None,
    date_from: str | None,
    date_to: str | None,
    search: str | None,
    category: str | None,
    account: str | None,
    month: str | None,
    force: bool,
) -> None:
    """Ekspor data transaksi ke CSV, XLSX, atau JSON."""
    state = get_state(ctx)

    def run() -> None:
        from ngkos_cli.services.export import export_transactions

        service = state.get_service()
        if month is not None and (date_from is not None or date_to is not None):
            raise InvalidInputError("Gunakan --month atau kombinasi --from/--to secara terpisah.")

        if month is not None:
            items = service.list_month_transactions(month)
            if limit is not None:
                if limit <= 0:
                    raise InvalidInputError("Limit harus lebih dari 0.")
                items = items[:limit]
        else:
            items = service.list_transactions(
                limit=limit,
                date_from=date_from,
                date_to=date_to,
                search=search,
                category=category,
                account=account,
            )

        resolved_fmt, written_path, _ = export_transactions(
            items,
            fmt=fmt,
            output_path=output,
            force=force,
        )
        if written_path is not None:
            if state.json_output:
                emit_json(
                    {
                        "format": resolved_fmt,
                        "path": str(written_path),
                        "count": len(items),
                    }
                )
            else:
                console(stderr=True).print(
                    f"[green][OK][/green] {len(items)} transaksi diekspor ke {written_path}"
                )

    execute(state, run)
