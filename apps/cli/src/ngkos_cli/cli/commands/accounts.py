"""Account CLI subcommands."""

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
from ngkos_cli.cli.render import render_account_balances
from ngkos_cli.config import AccountType
from ngkos_cli.services.export import serialize_account, serialize_account_balance
from ngkos_cli.utils.formatting import format_rupiah

__all__ = ("account_app",)


@click.group(
    name=config.CMD_ACCOUNT,
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=HELP_CONTEXT_SETTINGS,
    help="Kelola master data akun (tunai, bank, e-wallet).",
)
def account_app() -> None:
    """Grup perintah akun."""


@account_app.command("add")
@click.argument("name")
@click.option(
    "--type",
    "account_type",
    type=click.Choice(config.ACCOUNT_TYPES, case_sensitive=False),
    required=True,
    help="Tipe akun: cash, bank, atau ewallet.",
)
@click.option(
    "--saldo-awal",
    "--initial-balance",
    "initial_balance",
    default="0",
    help="Saldo awal akun.",
)
@click.pass_context
def cmd_account_add(
    ctx: click.Context,
    name: str,
    account_type: AccountType,
    initial_balance: str,
) -> None:
    """Tambahkan akun keuangan baru."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        acc = service.add_account(name, account_type, initial_balance)
        if state.json_output:
            emit_json(serialize_account(acc))
            return
        console().print(
            f"[green][OK][/green] Akun #{acc.id} '{acc.name}' ({acc.type}) "
            f"dengan saldo awal {format_rupiah(acc.initial_balance)} ditambahkan."
        )

    execute(state, run)


@account_app.command("list")
@click.option("--all", "show_all", is_flag=True, default=False, help="Sertakan akun nonaktif.")
@click.pass_context
def cmd_account_list(ctx: click.Context, show_all: bool) -> None:
    """Tampilkan daftar akun beserta saldo saat ini."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        accounts = service.list_accounts(include_inactive=show_all)
        if state.json_output:
            emit_json([serialize_account_balance(acc) for acc in accounts])
            return
        console().print(render_account_balances(accounts, show_status=show_all))

    execute(state, run)


@account_app.command("toggle")
@click.argument("identifier")
@click.pass_context
def cmd_account_toggle(ctx: click.Context, identifier: str) -> None:
    """Aktifkan atau nonaktifkan akun."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        acc = service.toggle_account(identifier)
        if state.json_output:
            emit_json(serialize_account(acc))
            return
        status_label = "aktif" if acc.is_active else "nonaktif"
        console().print(f"[green][OK][/green] Akun '{acc.name}' sekarang {status_label}.")

    execute(state, run)
