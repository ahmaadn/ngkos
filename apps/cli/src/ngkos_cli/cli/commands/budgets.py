"""Budget CLI subcommands."""

from __future__ import annotations

import click

from ngkos_cli import config
from ngkos_cli.cli.context import (
    HELP_CONTEXT_SETTINGS,
    NgkosClickGroup,
    console,
    emit_json,
    execute,
    get_state,
)
from ngkos_cli.cli.parser import parse_month
from ngkos_cli.cli.render import render_budgets_table
from ngkos_cli.services.export import serialize_budget_status
from ngkos_cli.utils.dates import format_month_key
from ngkos_cli.utils.formatting import format_rupiah

__all__ = ("budget_app",)


@click.group(
    name=config.CMD_BUDGET,
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=HELP_CONTEXT_SETTINGS,
    help="Kelola anggaran pengeluaran bulanan.",
)
def budget_app() -> None:
    """Grup perintah anggaran."""


@budget_app.command("set")
@click.argument("category")
@click.argument("limit_amount")
@click.option("--month", "-m", default=None, help="Format YYYY-MM (default bulan ini).")
@click.pass_context
def cmd_budget_set(
    ctx: click.Context,
    category: str,
    limit_amount: str,
    month: str | None,
) -> None:
    """Tetapkan atau perbarui anggaran bulanan untuk kategori pengeluaran."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        status = service.set_budget(category, limit_amount, month)
        if state.json_output:
            emit_json(serialize_budget_status(status))
            return
        console().print(
            f"[green][OK][/green] Anggaran {status.category_name} ({status.month}): "
            f"{format_rupiah(status.limit_amount)} (terpakai {status.usage_percent:.1f}%)"
        )

    execute(state, run)


@budget_app.command("status")
@click.option("--month", "-m", default=None, help="Format YYYY-MM (default bulan ini).")
@click.pass_context
def cmd_budget_status(ctx: click.Context, month: str | None) -> None:
    """Lihat status pemakaian anggaran bulanan."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        statuses = service.list_budget_statuses(month)
        if state.json_output:
            emit_json([serialize_budget_status(item) for item in statuses])
            return
        console().print(render_budgets_table(statuses))

    execute(state, run)


@budget_app.command("rm")
@click.argument("category")
@click.option("--month", "-m", default=None, help="Format YYYY-MM (default bulan ini).")
@click.pass_context
def cmd_budget_rm(
    ctx: click.Context,
    category: str,
    month: str | None,
) -> None:
    """Hapus anggaran bulanan untuk kategori tertentu."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        target_month = parse_month(month, service.today())
        removed_cat = service.remove_budget(category, target_month)
        month_key = format_month_key(target_month)
        if state.json_output:
            emit_json({"category": removed_cat.name, "month": month_key})
            return
        console().print(
            f"[green][OK][/green] Anggaran {removed_cat.name} untuk {month_key} dihapus."
        )

    execute(state, run)
