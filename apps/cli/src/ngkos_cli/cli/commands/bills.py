"""Recurring bill CLI subcommands."""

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
from ngkos_cli.cli.prompts import (
    announce_missing_fields,
    print_saved_transaction,
    prompt_date_if_missing,
    prompt_note_if_missing,
)
from ngkos_cli.cli.render import render_bills_table
from ngkos_cli.services.export import serialize_bill, serialize_bill_status
from ngkos_cli.utils.formatting import format_rupiah

__all__ = ("bill_app",)


@click.group(
    name=config.CMD_BILL,
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=HELP_CONTEXT_SETTINGS,
    help="Kelola tagihan rutin bulanan.",
)
def bill_app() -> None:
    """Grup perintah tagihan rutin."""


@bill_app.command("add")
@click.argument("name")
@click.argument("amount")
@click.option("-c", "--category", required=True, help="Kategori pengeluaran.")
@click.option("--due", type=int, required=True, help="Tanggal jatuh tempo tiap bulan (1-31).")
@click.option("-a", "--account", default=None, help="Akun pembayaran default.")
@click.pass_context
def cmd_bill_add(
    ctx: click.Context,
    name: str,
    amount: str,
    category: str,
    due: int,
    account: str | None,
) -> None:
    """Tambahkan template tagihan rutin bulanan."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        bill = service.add_recurring_bill(name, amount, category, due, account)
        if state.json_output:
            emit_json(serialize_bill(bill))
            return
        console().print(
            f"[green][OK][/green] Tagihan #{bill.id} '{bill.name}' "
            f"{format_rupiah(bill.amount)} (tgl {bill.due_day:02d}, "
            f"{bill.category_name}) ditambahkan."
        )

    execute(state, run)


@bill_app.command("list")
@click.option("--month", "-m", default=None, help="Format YYYY-MM (default bulan ini).")
@click.option(
    "--all",
    "show_all",
    is_flag=True,
    default=False,
    help="Tampilkan juga tagihan nonaktif.",
)
@click.pass_context
def cmd_bill_list(
    ctx: click.Context,
    month: str | None,
    show_all: bool,
) -> None:
    """Tampilkan daftar tagihan rutin beserta status pelunasan bulan terkait."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        statuses = service.list_recurring_bills(month, include_inactive=show_all)
        if state.json_output:
            emit_json([serialize_bill_status(item) for item in statuses])
            return
        console().print(render_bills_table(statuses))

    execute(state, run)


@bill_app.command("bayar")
@click.argument("identifier")
@click.argument("note", required=False, default=None)
@click.option("-d", "--date", "tx_date", default=None, help="Tanggal pembayaran.")
@click.option("-a", "--account", default=None, help="Akun pembayaran (opsional).")
@click.option("--amount", default=None, help="Override nominal tagihan jika berbeda.")
@click.pass_context
def cmd_bill_pay(
    ctx: click.Context,
    identifier: str,
    note: str | None,
    tx_date: str | None,
    account: str | None,
    amount: str | None,
) -> None:
    """Catat pelunasan tagihan rutin sebagai transaksi pengeluaran."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        missing: list[str] = []
        if note is None or not note.strip():
            missing.append("catatan")
        if tx_date is None:
            missing.append("tanggal")
        announce_missing_fields(missing, state)

        resolved_note = prompt_note_if_missing(note, label="Catatan pembayaran")
        resolved_date = prompt_date_if_missing(service, tx_date)

        tx = service.pay_recurring_bill(
            identifier,
            resolved_note,
            resolved_date,
            account=account,
            amount=amount,
        )
        print_saved_transaction(tx, service, state)

    execute(state, run)


@bill_app.command("toggle")
@click.argument("identifier")
@click.pass_context
def cmd_bill_toggle(ctx: click.Context, identifier: str) -> None:
    """Aktifkan atau nonaktifkan tagihan rutin."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        bill = service.toggle_recurring_bill(identifier)
        if state.json_output:
            emit_json(serialize_bill(bill))
            return
        status_label = "aktif" if bill.is_active else "nonaktif"
        console().print(f"[green][OK][/green] Tagihan '{bill.name}' sekarang {status_label}.")

    execute(state, run)
