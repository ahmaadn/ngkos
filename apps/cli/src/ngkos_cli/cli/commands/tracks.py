"""Transaction tracks CLI subcommands."""

from __future__ import annotations

import click

from ngkos_cli import config
from ngkos_cli.cli.context import (
    HELP_CONTEXT_SETTINGS,
    NgkosClickGroup,
    confirm_destructive,
    console,
    execute,
    get_state,
)
from ngkos_cli.cli.render import (
    TRACK_PERIOD_LABELS,
    render_track_category_bars,
    render_track_summary_grid,
    render_tracks_table,
    render_transactions_table,
)
from ngkos_cli.config import TrackPeriod

__all__ = ("track_app",)


@click.group(
    name=config.CMD_TRACK,
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=HELP_CONTEXT_SETTINGS,
    help="Kelola track transaksi (grup kategori virtual untuk analitik & chart).",
)
def track_app() -> None:
    """Grup perintah track transaksi."""


@track_app.command("list")
@click.option(
    "--period",
    "-p",
    type=click.Choice(config.TRACK_PERIODS),
    default="month",
    show_default=True,
    help="Rentang waktu analitik.",
)
@click.option("--month", "-m", default=None, help="Bulan acuan (YYYY-MM).")
@click.pass_context
def cmd_track_list(ctx: click.Context, period: TrackPeriod, month: str | None) -> None:
    """Tampilkan daftar track beserta total dan tren."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        summaries = service.list_track_summaries(period=period, reference_month=month)
        console().print(render_tracks_table(summaries))

    execute(state, run)


@track_app.command("add")
@click.argument("name")
@click.option(
    "--category",
    "-c",
    "categories",
    multiple=True,
    help="Kategori yang dimasukkan (bisa diulang beberapa kali).",
)
@click.option("--desc", "--description", "description", default="", help="Deskripsi singkat track.")
@click.option("--order", "sort_order", type=int, default=0, help="Urutan tampilan track.")
@click.pass_context
def cmd_track_add(
    ctx: click.Context,
    name: str,
    categories: tuple[str, ...],
    description: str,
    sort_order: int,
) -> None:
    """Buat track baru dan tautkan kategori."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        track = service.create_track(
            name,
            description=description,
            sort_order=sort_order,
            categories=categories,
        )
        console().print(
            f"[green]Track #{track.id} '{track.name}' dibuat "
            f"({len(track.category_ids)} kategori).[/green]"
        )

    execute(state, run)


@track_app.command("show")
@click.argument("identifier")
@click.option(
    "--period",
    "-p",
    type=click.Choice(config.TRACK_PERIODS),
    default="month",
    show_default=True,
    help="Rentang waktu analitik.",
)
@click.option("--month", "-m", default=None, help="Bulan acuan (YYYY-MM).")
@click.option(
    "--limit", "-n", type=int, default=20, show_default=True, help="Batas baris transaksi."
)
@click.pass_context
def cmd_track_show(
    ctx: click.Context,
    identifier: str,
    period: TrackPeriod,
    month: str | None,
    limit: int,
) -> None:
    """Tampilkan ringkasan, perbandingan kategori, dan transaksi dalam track."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        detail = service.get_track_detail(identifier, period=period, reference_month=month)
        summary = detail.summary
        out = console()
        period_label = TRACK_PERIOD_LABELS.get(period, period)
        out.print(f"[bold cyan]Track: {summary.track.name}[/bold cyan] ({period_label})")
        if summary.track.description:
            out.print(f"[dim]{summary.track.description}[/dim]")
        out.print(render_track_summary_grid(summary, detail.average_amount, detail.average_label))
        out.print()
        out.print("[bold]Perbandingan Kategori[/bold]")
        out.print(
            render_track_category_bars(
                summary.category_metrics,
                is_mixed=(summary.category_mode == "mixed"),
            )
        )
        out.print()
        shown_txs = detail.transactions[:limit] if limit > 0 else detail.transactions
        out.print(render_transactions_table(shown_txs, f"Transaksi ({len(detail.transactions)})"))

    execute(state, run)


@track_app.command("edit")
@click.argument("identifier")
@click.option("--name", default=None, help="Nama baru track.")
@click.option("--desc", "--description", "description", default=None, help="Deskripsi baru track.")
@click.option(
    "--category",
    "-c",
    "categories",
    multiple=True,
    help="Ganti seluruh daftar kategori pada track (bisa diulang).",
)
@click.option("--order", "sort_order", type=int, default=None, help="Urutan tampilan baru.")
@click.pass_context
def cmd_track_edit(
    ctx: click.Context,
    identifier: str,
    name: str | None,
    description: str | None,
    categories: tuple[str, ...],
    sort_order: int | None,
) -> None:
    """Ubah metadata atau daftar kategori track."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        updated = service.update_track(
            identifier,
            name=name,
            description=description,
            sort_order=sort_order,
            categories=categories if categories else None,
        )
        console().print(
            f"[green]Track #{updated.id} '{updated.name}' diperbarui "
            f"({len(updated.category_ids)} kategori).[/green]"
        )

    execute(state, run)


@track_app.command("rm")
@click.argument("identifier")
@click.option("--yes", "-y", is_flag=True, default=False, help="Hapus tanpa konfirmasi.")
@click.pass_context
def cmd_track_rm(ctx: click.Context, identifier: str, yes: bool) -> None:
    """Hapus track (tidak menghapus transaksi atau kategori)."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        track = service.get_track(identifier)
        if not confirm_destructive(
            f"Hapus track '{track.name}'? Transaksi & kategori tidak berubah.",
            force=yes,
            state=state,
        ):
            return
        deleted = service.delete_track(track.id)
        console().print(
            f"[green]Track '{deleted.name}' dihapus. Semua transaksi tetap aman.[/green]"
        )

    execute(state, run)
