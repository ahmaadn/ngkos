"""Transaction, balance, and monthly summary CLI commands."""

from __future__ import annotations

import click
from rich.panel import Panel

from ngkos_cli import config
from ngkos_cli.cli.context import (
    confirm_destructive,
    console,
    emit_json,
    execute,
    fail,
    get_state,
)
from ngkos_cli.cli.parser import parse_date, parse_month
from ngkos_cli.cli.prompts import (
    announce_missing_fields,
    print_saved_transaction,
    prompt_account_if_missing,
    prompt_amount_if_missing,
    prompt_category_if_missing,
    prompt_date_if_missing,
    prompt_note_if_missing,
)
from ngkos_cli.cli.render import (
    render_account_balances,
    render_budgets_table,
    render_category_breakdown,
    render_monthly_summary,
    render_transaction_children_table,
    render_transaction_detail,
    render_transactions_table,
)
from ngkos_cli.config import CategoryType, TransactionType
from ngkos_cli.exceptions import InvalidInputError, ParentAmountExceededError
from ngkos_cli.services.export import (
    serialize_account_balance,
    serialize_monthly_summary,
    serialize_transaction,
)
from ngkos_cli.utils.dates import start_of_month
from ngkos_cli.utils.formatting import format_rupiah

__all__ = ("register_transaction_commands",)


def _handle_income_or_expense(
    ctx: click.Context,
    tx_type: CategoryType,
    amount: str | None,
    note: str | None,
    tx_date: str | None,
    category: str | None,
    account: str | None,
    *,
    parent_id: int | None = None,
    raise_parent: bool = False,
) -> None:
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        if parent_id is not None:
            parent = service.get_transaction(parent_id)
            if parent.type != "expense":
                raise InvalidInputError("Transaksi induk harus bertipe pengeluaran.")
            if parent.parent_transaction_id is not None:
                raise InvalidInputError(
                    "Detail transaksi tidak dapat memiliki sub-detail (maksimal 1 level)."
                )
            if account is not None and account.strip():
                requested_account = service.resolve_account(account, active_only=False)
                if requested_account.id != parent.account_id:
                    raise InvalidInputError(
                        "Akun detail harus mengikuti transaksi induk. "
                        "Ubah akun pada transaksi induk jika diperlukan."
                    )
            if tx_date is not None and tx_date.strip():
                requested_date = parse_date(tx_date, service.today())
                if requested_date != parent.transaction_date:
                    raise InvalidInputError(
                        "Tanggal detail harus mengikuti transaksi induk. "
                        "Ubah tanggal pada transaksi induk jika diperlukan."
                    )

        missing: list[str] = []
        if amount is None or not amount.strip():
            missing.append("nominal")
        if category is None or not category.strip():
            missing.append("kategori")
        if note is None or not note.strip():
            missing.append("catatan")
        if parent_id is None and tx_date is None:
            missing.append("tanggal")

        announce_missing_fields(missing, state)

        resolved_amount = prompt_amount_if_missing(amount)
        resolved_category = prompt_category_if_missing(service, category, tx_type)
        resolved_note = prompt_note_if_missing(note)
        resolved_date = (
            ""
            if parent_id is not None and tx_date is None
            else (prompt_date_if_missing(service, tx_date))
        )

        try:
            tx = service.record_transaction(
                tx_type,
                resolved_amount,
                resolved_note,
                resolved_date,
                account=account,
                category=resolved_category,
                parent_transaction_id=parent_id,
                raise_parent=raise_parent,
            )
        except ParentAmountExceededError as err:
            if state.json_output:
                fail(f"{err} Gunakan flag --raise-parent untuk menaikkan nominal induk.", state)
            con = console()
            con.print(f"[yellow][!][/yellow] {err}")
            if not click.confirm(
                f"Naikkan nominal induk #{err.parent_id} ke "
                f"{format_rupiah(err.new_allocated_amount)}?",
                default=False,
            ):
                con.print("[dim]Dibatalkan.[/dim]")
                return
            tx = service.record_transaction(
                tx_type,
                resolved_amount,
                resolved_note,
                resolved_date,
                account=account,
                category=resolved_category,
                parent_transaction_id=parent_id,
                raise_parent=True,
            )
        print_saved_transaction(tx, service, state)

    execute(state, run)


@click.command(name=config.CMD_OUT)
@click.argument("amount", required=False, default=None)
@click.argument("note", required=False, default=None)
@click.option(
    "-d",
    "--date",
    "tx_date",
    default=None,
    help="Tanggal (YYYY-MM-DD, 19/11, kemarin, hari ini).",
)
@click.option(
    "-c",
    "--category",
    default=None,
    help="Nama atau ID kategori pengeluaran.",
)
@click.option(
    "-a",
    "--account",
    default=None,
    help="Nama atau ID akun (default: Tunai).",
)
@click.option(
    "--parent",
    "parent_id",
    type=int,
    default=None,
    help="ID transaksi pengeluaran induk untuk menambah rincian detail.",
)
@click.option(
    "--raise-parent",
    is_flag=True,
    default=False,
    help="Otomatis naikkan nominal induk jika total detail melebihi induk.",
)
@click.pass_context
def cmd_out(
    ctx: click.Context,
    amount: str | None,
    note: str | None,
    tx_date: str | None,
    category: str | None,
    account: str | None,
    parent_id: int | None,
    raise_parent: bool,
) -> None:
    """Catat transaksi pengeluaran."""
    _handle_income_or_expense(
        ctx,
        "expense",
        amount,
        note,
        tx_date,
        category,
        account,
        parent_id=parent_id,
        raise_parent=raise_parent,
    )


@click.command(name=config.CMD_IN)
@click.argument("amount", required=False, default=None)
@click.argument("note", required=False, default=None)
@click.option(
    "-d",
    "--date",
    "tx_date",
    default=None,
    help="Tanggal (YYYY-MM-DD, 19/11, kemarin, hari ini).",
)
@click.option(
    "-c",
    "--category",
    default=None,
    help="Nama atau ID kategori pemasukan.",
)
@click.option(
    "-a",
    "--account",
    default=None,
    help="Nama atau ID akun (default: Tunai).",
)
@click.pass_context
def cmd_in(
    ctx: click.Context,
    amount: str | None,
    note: str | None,
    tx_date: str | None,
    category: str | None,
    account: str | None,
) -> None:
    """Catat transaksi pemasukan."""
    _handle_income_or_expense(ctx, "income", amount, note, tx_date, category, account)


@click.command(name=config.CMD_TF)
@click.argument("amount", required=False, default=None)
@click.argument("note", required=False, default=None)
@click.option("-d", "--date", "tx_date", default=None, help="Tanggal transaksi.")
@click.option("--from", "from_account", default=None, help="Akun asal.")
@click.option("--to", "to_account", default=None, help="Akun tujuan.")
@click.pass_context
def cmd_tf(
    ctx: click.Context,
    amount: str | None,
    note: str | None,
    tx_date: str | None,
    from_account: str | None,
    to_account: str | None,
) -> None:
    """Catat transfer saldo antar akun."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        missing: list[str] = []
        if amount is None or not amount.strip():
            missing.append("nominal")
        if from_account is None or not from_account.strip():
            missing.append("akun asal")
        if to_account is None or not to_account.strip():
            missing.append("akun tujuan")
        if note is None or not note.strip():
            missing.append("catatan")
        if tx_date is None:
            missing.append("tanggal")

        announce_missing_fields(missing, state)

        resolved_amount = prompt_amount_if_missing(amount)
        resolved_from = prompt_account_if_missing(service, from_account, "Akun asal")
        resolved_to = prompt_account_if_missing(service, to_account, "Akun tujuan")
        resolved_note = prompt_note_if_missing(note)
        resolved_date = prompt_date_if_missing(service, tx_date)

        tx = service.record_transaction(
            "transfer",
            resolved_amount,
            resolved_note,
            resolved_date,
            account=resolved_from,
            to_account=resolved_to,
        )
        print_saved_transaction(tx, service, state)

    execute(state, run)


@click.command(name=config.CMD_LOG)
@click.option(
    "--limit",
    "-n",
    type=int,
    default=config.DEFAULT_LOG_LIMIT,
    show_default=True,
    help="Batasi jumlah baris.",
)
@click.option("--from", "date_from", default=None, help="Tanggal awal (YYYY-MM-DD).")
@click.option("--to", "date_to", default=None, help="Tanggal akhir (YYYY-MM-DD).")
@click.option(
    "--cari",
    "--search",
    "search",
    default=None,
    help="Cari teks pada catatan/kategori/akun.",
)
@click.option("-c", "--category", default=None, help="Filter kategori.")
@click.option("-a", "--account", default=None, help="Filter akun.")
@click.option(
    "-t",
    "--type",
    "tx_type",
    type=click.Choice(config.TRANSACTION_TYPES, case_sensitive=False),
    default=None,
    help="Filter tipe (income/expense/transfer).",
)
@click.option(
    "--all",
    "include_all",
    is_flag=True,
    default=False,
    help="Tampilkan transaksi induk sekaligus seluruh detail.",
)
@click.option(
    "--parent",
    "parent_id",
    type=int,
    default=None,
    help="Tampilkan hanya detail milik ID transaksi induk tertentu.",
)
@click.pass_context
def cmd_log(
    ctx: click.Context,
    limit: int | None,
    date_from: str | None,
    date_to: str | None,
    search: str | None,
    category: str | None,
    account: str | None,
    tx_type: TransactionType | None,
    include_all: bool,
    parent_id: int | None,
) -> None:
    """Tampilkan riwayat transaksi dengan filter opsional."""
    state = get_state(ctx)

    def run() -> None:
        if include_all and parent_id is not None:
            raise InvalidInputError("Gunakan --all atau --parent secara terpisah.")
        service = state.get_service()
        if parent_id is not None:
            parent = service.get_transaction(parent_id)
            if parent.parent_transaction_id is not None:
                raise InvalidInputError(
                    f"Transaksi #{parent_id} adalah detail, bukan transaksi induk."
                )
            if parent.type != "expense":
                raise InvalidInputError(
                    "Detail transaksi hanya tersedia untuk transaksi pengeluaran."
                )
        items = service.list_transactions(
            limit=limit,
            date_from=date_from,
            date_to=date_to,
            search=search,
            category=category,
            account=account,
            transaction_type=tx_type,
            include_children=include_all,
            parent_transaction_id=parent_id,
        )
        if state.json_output:
            emit_json([serialize_transaction(item) for item in items])
            return
        if not items:
            console().print("[dim]Belum ada transaksi yang cocok.[/dim]")
            return
        title = (
            f"Detail Transaksi #{parent_id} ({len(items)})"
            if parent_id is not None
            else f"Riwayat Transaksi ({len(items)})"
        )
        console().print(render_transactions_table(items, title))

    execute(state, run)


@click.command(name=config.CMD_DETAIL)
@click.argument("transaction_id", type=int)
@click.pass_context
def cmd_detail(ctx: click.Context, transaction_id: int) -> None:
    """Tampilkan ringkasan transaksi induk dan daftar detail rinciannya."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        parent = service.get_transaction(transaction_id)
        children = service.list_transaction_children(transaction_id)
        if state.json_output:
            emit_json(
                {
                    "parent": serialize_transaction(parent),
                    "children": [serialize_transaction(child) for child in children],
                    "allocated_amount": parent.allocated_amount,
                    "unallocated_amount": parent.unallocated_amount,
                }
            )
            return
        con = console()
        con.print(
            Panel(
                render_transaction_detail(parent),
                title=f"[b]Detail Transaksi #{parent.id}[/b]",
                border_style="cyan",
                expand=False,
            )
        )
        if children:
            con.print(render_transaction_children_table(children))
        else:
            con.print("[dim]Belum ada rincian detail untuk transaksi ini.[/dim]")

    execute(state, run)


@click.command(name=config.CMD_EDIT)
@click.argument("transaction_id", type=int)
@click.option("--amount", default=None, help="Nominal baru.")
@click.option("--note", default=None, help="Catatan baru.")
@click.option("-d", "--date", "tx_date", default=None, help="Tanggal baru.")
@click.option("-c", "--category", default=None, help="Kategori baru.")
@click.option(
    "-a",
    "--account",
    "--from",
    "account",
    default=None,
    help="Akun baru (atau akun asal).",
)
@click.option(
    "--to",
    "to_account",
    default=None,
    help="Akun tujuan baru (khusus transfer).",
)
@click.option(
    "--raise-parent",
    is_flag=True,
    default=False,
    help="Otomatis naikkan nominal induk jika total detail melebihi induk.",
)
@click.pass_context
def cmd_edit(
    ctx: click.Context,
    transaction_id: int,
    amount: str | None,
    note: str | None,
    tx_date: str | None,
    category: str | None,
    account: str | None,
    to_account: str | None,
    raise_parent: bool,
) -> None:
    """Perbarui data transaksi berdasarkan ID."""
    state = get_state(ctx)

    def run() -> None:
        if all(val is None for val in (amount, note, tx_date, category, account, to_account)):
            raise InvalidInputError(
                "Berikan minimal satu field untuk diubah (--amount, --note, -d, -c, -a, atau --to)."
            )
        service = state.get_service()
        try:
            updated = service.update_transaction(
                transaction_id,
                amount=amount,
                note=note,
                transaction_date=tx_date,
                category=category,
                account=account,
                to_account=to_account,
                raise_parent=raise_parent,
            )
        except ParentAmountExceededError as err:
            if state.json_output:
                fail(f"{err} Gunakan flag --raise-parent untuk menaikkan nominal induk.", state)
            con = console()
            con.print(f"[yellow][!][/yellow] {err}")
            if not click.confirm(
                f"Naikkan nominal induk #{err.parent_id} ke "
                f"{format_rupiah(err.new_allocated_amount)}?",
                default=False,
            ):
                con.print("[dim]Dibatalkan.[/dim]")
                return
            updated = service.update_transaction(
                transaction_id,
                amount=amount,
                note=note,
                transaction_date=tx_date,
                category=category,
                account=account,
                to_account=to_account,
                raise_parent=True,
            )
        if state.json_output:
            emit_json({"transaction": serialize_transaction(updated)})
            return
        console().print(
            f"[green][OK][/green] Transaksi #{updated.id} diperbarui: "
            f"{format_rupiah(updated.amount)} | {updated.transaction_date.isoformat()} "
            f'| "{updated.note}"'
        )

    execute(state, run)


@click.command(name=config.CMD_RM)
@click.argument("transaction_id", type=int)
@click.option("--force", "-f", is_flag=True, default=False, help="Hapus tanpa konfirmasi.")
@click.pass_context
def cmd_rm(
    ctx: click.Context,
    transaction_id: int,
    force: bool,
) -> None:
    """Hapus transaksi berdasarkan ID."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        existing = service.get_transaction(transaction_id)
        child_warning = (
            f" (memiliki {existing.detail_count} transaksi detail yang juga akan ikut terhapus)"
            if existing.has_details
            else ""
        )
        confirmed = confirm_destructive(
            f"Hapus transaksi #{existing.id} ({existing.transaction_date.isoformat()} "
            f'{format_rupiah(existing.amount)} - "{existing.note}"){child_warning}?',
            force=force,
            state=state,
        )
        if not confirmed:
            return

        deleted = service.delete_transaction(transaction_id)
        if state.json_output:
            emit_json({"deleted": serialize_transaction(deleted)})
            return
        console().print(f"[green][OK][/green] Transaksi #{deleted.id} dihapus.")

    execute(state, run)


@click.command(name=config.CMD_BALANCE)
@click.pass_context
def cmd_balance(ctx: click.Context) -> None:
    """Tampilkan saldo seluruh akun aktif dan total saldo."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        balances = service.get_account_balances(include_inactive=False)
        if state.json_output:
            emit_json(
                {
                    "accounts": [serialize_account_balance(b) for b in balances],
                    "total_balance": sum(b.current_balance for b in balances),
                }
            )
            return
        console().print(render_account_balances(balances))

    execute(state, run)


@click.command(name=config.CMD_SUMMARY)
@click.option(
    "--month",
    "-m",
    default=None,
    help="Format YYYY-MM (default bulan ini).",
)
@click.pass_context
def cmd_summary(ctx: click.Context, month: str | None) -> None:
    """Tampilkan rekapitulasi kas, kategori, dan anggaran bulanan."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        target_month = parse_month(month, service.today())
        summary = service.get_monthly_summary(target_month)
        if state.json_output:
            emit_json(serialize_monthly_summary(summary))
            return
        con = console()
        is_current = target_month == start_of_month(service.today())
        con.print(render_monthly_summary(summary, show_forecast=is_current))
        con.print(render_category_breakdown(summary))
        if summary.budget_statuses:
            con.print(render_budgets_table(summary.budget_statuses))

    execute(state, run)


def register_transaction_commands(root: click.Group) -> None:
    """Register transaction, balance, and summary commands on the root group."""
    root.add_command(cmd_out)
    root.add_command(cmd_in)
    root.add_command(cmd_tf)
    root.add_command(cmd_log)
    root.add_command(cmd_detail)
    root.add_command(cmd_edit)
    root.add_command(cmd_rm)
    root.add_command(cmd_balance)
    root.add_command(cmd_summary)
