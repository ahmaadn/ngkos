"""Click-based CLI interface for ngkos."""

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NoReturn

import click
from rich.console import Console

from ngkos_cli import config
from ngkos_cli.cli.parser import parse_amount, parse_date, parse_month
from ngkos_cli.cli.render import (
    format_budget_range,
    render_account_balances,
    render_bills_table,
    render_budgets_table,
    render_categories_table,
    render_category_breakdown,
    render_monthly_summary,
    render_plan_detail,
    render_plan_groups_table,
    render_plan_links_table,
    render_plans_table,
    render_transactions_table,
)
from ngkos_cli.config import (
    AccountType,
    CategoryType,
    PlanPriority,
    PlanStatus,
    TransactionType,
)
from ngkos_cli.domain.models import Transaction
from ngkos_cli.exceptions import InvalidInputError, NgkosError
from ngkos_cli.services.export import (
    export_transactions,
    serialize_account,
    serialize_account_balance,
    serialize_bill,
    serialize_bill_status,
    serialize_budget_status,
    serialize_category,
    serialize_monthly_summary,
    serialize_plan,
    serialize_plan_group,
    serialize_plan_group_summary,
    serialize_plan_link,
    serialize_transaction,
)
from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.storage.sqlite import resolve_db_path
from ngkos_cli.utils.dates import format_month_key, start_of_month
from ngkos_cli.utils.formatting import format_rupiah


def _build_alias_lookup(
    aliases: dict[str, tuple[str, ...]],
) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for canonical, alt_names in aliases.items():
        for alias in alt_names:
            lookup[alias.lower()] = canonical
    return lookup


_ROOT_ALIAS_MAP = _build_alias_lookup(config.DEFAULT_COMMAND_ALIASES)
_SUBCOMMAND_ALIASES: dict[str, str] = {
    "pay": "bayar",
    "remove": "rm",
    "delete": "rm",
}

_HELP_CONTEXT_SETTINGS: dict[str, Any] = {"help_option_names": ["-h", "--help"]}


class NgkosClickGroup(click.Group):
    """Custom Click group supporting command aliases and global flags anywhere."""

    def get_command(self, ctx: click.Context, cmd_name: str) -> click.Command | None:
        cmd = super().get_command(ctx, cmd_name)
        if cmd is not None:
            return cmd
        normalized = cmd_name.lower()
        target = _ROOT_ALIAS_MAP.get(normalized) or _SUBCOMMAND_ALIASES.get(normalized)
        if target is not None:
            return super().get_command(ctx, target)
        return None

    def parse_args(self, ctx: click.Context, args: list[str]) -> list[str]:
        if ctx.parent is None:
            args = _hoist_global_flags(args)
        return super().parse_args(ctx, args)


def _hoist_global_flags(args: Sequence[str]) -> list[str]:
    """Move `--json` and `--db` options ahead of subcommands for flexible flag placement."""
    hoisted: list[str] = []
    remaining: list[str] = []
    idx = 0
    total = len(args)

    while idx < total:
        token = args[idx]
        if token == "--":
            remaining.extend(args[idx:])
            break
        if token == "--json":
            hoisted.append(token)
        elif token == "--db":
            if idx + 1 < total:
                hoisted.extend((token, args[idx + 1]))
                idx += 1
            else:
                hoisted.append(token)
        elif token.startswith("--db="):
            hoisted.append(token)
        else:
            remaining.append(token)
        idx += 1

    return [*hoisted, *remaining]


@dataclass
class CliState:
    """Shared CLI execution context."""

    db_path: Path | None = None
    json_output: bool = False
    _service: ServiceNgkos | None = None

    def get_service(self) -> ServiceNgkos:
        """Lazily initialize and return `ServiceNgkos`."""
        if self._service is None:
            self._service = ServiceNgkos.new(self.db_path)
        return self._service

    def close(self) -> None:
        """Close the active service if opened."""
        if self._service is not None:
            self._service.close()
            self._service = None


def _console(stderr: bool = False) -> Console:
    return Console(stderr=stderr)


def _get_state(ctx: click.Context) -> CliState:
    obj = ctx.obj
    if isinstance(obj, CliState):
        return obj
    state = CliState()
    ctx.obj = state
    return state


def _emit_json(data: Any) -> None:
    click.echo(json.dumps({"ok": True, "data": data}, ensure_ascii=False, indent=2))


def _fail(message: str, state: CliState, exit_code: int = 1) -> NoReturn:
    if state.json_output:
        click.echo(
            json.dumps({"ok": False, "error": message}, ensure_ascii=False),
            err=True,
        )
    else:
        _console(stderr=True).print(f"[bold red][ERR][/bold red] {message}")
    raise click.exceptions.Exit(exit_code)


def _execute(state: CliState, action: Callable[[], None]) -> None:
    try:
        action()
    except NgkosError as err:
        _fail(str(err), state, exit_code=1)


def _join_indonesian_list(items: Sequence[str]) -> str:
    if len(items) <= 1:
        return items[0] if items else ""
    if len(items) == 2:
        return f"{items[0]} dan {items[1]}"
    return f"{', '.join(items[:-1])}, dan {items[-1]}"


def _prompt_value(label: str, *, default: str | None = None) -> str:
    suffix = f" [{default}]" if default is not None else ""
    prompt_text = f"> {label}{suffix} : "
    try:
        raw = input(prompt_text)
    except EOFError as err:
        raise InvalidInputError(f"Input '{label}' dibatalkan.") from err
    if not raw.strip() and default is not None:
        return default
    return raw


def _prompt_amount_if_missing(raw_amount: str | None) -> str:
    if raw_amount is not None and raw_amount.strip():
        parse_amount(raw_amount)
        return raw_amount
    while True:
        entered = _prompt_value("Nominal")
        try:
            parse_amount(entered)
            return entered
        except InvalidInputError as err:
            _console(stderr=True).print(f"[red]! {err}[/red]")


def _prompt_category_if_missing(
    service: ServiceNgkos,
    raw_category: str | None,
    category_type: CategoryType,
) -> str:
    if raw_category is not None and raw_category.strip():
        service.resolve_category(raw_category, category_type, active_only=True)
        return raw_category
    categories = service.list_categories(category_type=category_type, include_inactive=False)
    options = ", ".join(c.name for c in categories)
    _console().print(f"[dim]Pilihan kategori: {options}[/dim]")
    while True:
        entered = _prompt_value("Kategori")
        try:
            service.resolve_category(entered, category_type, active_only=True)
            return entered
        except InvalidInputError as err:
            _console(stderr=True).print(f"[red]! {err}[/red]")


def _prompt_account_if_missing(
    service: ServiceNgkos,
    raw_account: str | None,
    label: str,
) -> str:
    if raw_account is not None and raw_account.strip():
        service.resolve_account(raw_account, active_only=True)
        return raw_account
    accounts = service.list_accounts(include_inactive=False)
    options = ", ".join(acc.name for acc in accounts)
    _console().print(f"[dim]Pilihan akun: {options}[/dim]")
    while True:
        entered = _prompt_value(label)
        try:
            service.resolve_account(entered, active_only=True)
            return entered
        except InvalidInputError as err:
            _console(stderr=True).print(f"[red]! {err}[/red]")


def _prompt_note_if_missing(raw_note: str | None, label: str = "Catatan transaksi") -> str:
    if raw_note is not None and raw_note.strip():
        return raw_note.strip()
    while True:
        entered = _prompt_value(label).strip()
        if entered:
            return entered
        _console(stderr=True).print("[red]! Catatan tidak boleh kosong.[/red]")


def _prompt_date_if_missing(service: ServiceNgkos, raw_date: str | None) -> str:
    if raw_date is not None:
        parse_date(raw_date, service.today())
        return raw_date
    today_str = service.today().isoformat()
    while True:
        entered = _prompt_value("Tanggal", default=today_str)
        try:
            parse_date(entered, service.today())
            return entered
        except InvalidInputError as err:
            _console(stderr=True).print(f"[red]! {err}[/red]")


def _announce_missing_fields(missing: Sequence[str], state: CliState) -> None:
    if not missing:
        return
    joined = _join_indonesian_list(missing).capitalize()
    if state.json_output:
        _fail(f"{joined} wajib diisi saat menggunakan mode --json.", state)
    _console().print(f"[yellow]! {joined} wajib diisi.[/yellow]")


def _print_saved_transaction(
    tx: Transaction,
    service: ServiceNgkos,
    state: CliState,
) -> None:
    if state.json_output:
        budget_status = (
            service.get_budget_alert(tx.category_id, tx.transaction_date)
            if tx.type == "expense"
            else None
        )
        payload: dict[str, Any] = {"transaction": serialize_transaction(tx)}
        if budget_status is not None:
            payload["budget"] = serialize_budget_status(budget_status)
        _emit_json(payload)
        return

    if tx.type == "expense":
        label = "Keluar"
        detail = tx.category_name or "-"
        extra = f" ({tx.account_name})"
    elif tx.type == "income":
        label = "Masuk"
        detail = tx.category_name or "-"
        extra = f" ({tx.account_name})"
    else:
        label = "Transfer"
        detail = f"{tx.account_name} -> {tx.to_account_name or '?'}"
        extra = ""

    _console().print(
        f"[green][OK][/green] Tersimpan: {label} {format_rupiah(tx.amount)} | "
        f'{tx.transaction_date.isoformat()} | {detail}{extra} | "{tx.note}"'
    )

    if tx.type == "expense" and tx.category_id is not None:
        budget_status = service.get_budget_alert(tx.category_id, tx.transaction_date)
        if budget_status is not None:
            if budget_status.usage_percent >= 100.0:
                _console().print(
                    f"[bold red][!] Anggaran {budget_status.category_name} terlampaui: "
                    f"{format_rupiah(budget_status.spent_amount)} / "
                    f"{format_rupiah(budget_status.limit_amount)} "
                    f"({budget_status.usage_percent:.1f}%)[/bold red]"
                )
            elif budget_status.usage_percent >= config.BUDGET_WARNING_PERCENT:
                _console().print(
                    f"[yellow][!] Anggaran {budget_status.category_name} mendekati batas: "
                    f"{budget_status.usage_percent:.1f}% terpakai "
                    f"(sisa {format_rupiah(budget_status.remaining_amount)})[/yellow]"
                )


def _launch_tui(service: ServiceNgkos) -> None:
    from ngkos_cli.tui.app import NgkosApp

    NgkosApp(service).run()


def _version_callback(
    ctx: click.Context, _param: click.Parameter, value: bool
) -> None:
    if not value or ctx.resilient_parsing:
        return
    click.echo(f"{config.APP_NAME} {config.APP_VERSION}")
    ctx.exit(0)


@click.group(
    name=config.APP_NAME,
    cls=NgkosClickGroup,
    invoke_without_command=True,
    context_settings=_HELP_CONTEXT_SETTINGS,
    help="Buku kas harian anak kos — jalankan tanpa argumen untuk membuka TUI.",
)
@click.option(
    "--db",
    type=click.Path(path_type=Path),
    default=None,
    help="Path file database SQLite.",
)
@click.option(
    "--json",
    "json_output",
    is_flag=True,
    default=False,
    help="Output format JSON terstruktur.",
)
@click.option(
    "-v",
    "--version",
    is_flag=True,
    is_eager=True,
    expose_value=False,
    callback=_version_callback,
    help="Tampilkan versi aplikasi.",
)
@click.pass_context
def app(
    ctx: click.Context,
    db: Path | None,
    json_output: bool,
) -> None:
    """Inisialisasi context global dan buka TUI bila dipanggil tanpa subcommand."""
    state = CliState(db_path=db, json_output=json_output)
    ctx.obj = state
    ctx.call_on_close(state.close)

    if ctx.invoked_subcommand is None:
        _execute(state, lambda: _launch_tui(state.get_service()))


@click.group(
    name=config.CMD_BUDGET,
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=_HELP_CONTEXT_SETTINGS,
    help="Kelola anggaran pengeluaran bulanan.",
)
def budget_app() -> None:
    """Grup perintah anggaran."""


@click.group(
    name=config.CMD_BILL,
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=_HELP_CONTEXT_SETTINGS,
    help="Kelola tagihan rutin bulanan.",
)
def bill_app() -> None:
    """Grup perintah tagihan rutin."""


@click.group(
    name=config.CMD_PLAN,
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=_HELP_CONTEXT_SETTINGS,
    help="Kelola rencana pembelian masa mendatang (grup, budget min-max, link, status).",
)
def plan_app() -> None:
    """Grup perintah rencana pembelian."""


@click.group(
    name="group",
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=_HELP_CONTEXT_SETTINGS,
    help="Kelola grup rencana pembelian.",
)
def plan_group_app() -> None:
    """Grup perintah grup plan."""


@click.group(
    name="link",
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=_HELP_CONTEXT_SETTINGS,
    help="Kelola link pembelian pada plan.",
)
def plan_link_app() -> None:
    """Grup perintah link pembelian plan."""


@click.group(
    name=config.CMD_ACCOUNT,
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=_HELP_CONTEXT_SETTINGS,
    help="Kelola master data akun (tunai, bank, e-wallet).",
)
def account_app() -> None:
    """Grup perintah akun."""


@click.group(
    name=config.CMD_CATEGORY,
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=_HELP_CONTEXT_SETTINGS,
    help="Kelola master data kategori pemasukan dan pengeluaran.",
)
def category_app() -> None:
    """Grup perintah kategori."""


app.add_command(budget_app)
app.add_command(bill_app)
plan_app.add_command(plan_group_app)
plan_app.add_command(plan_link_app)
app.add_command(plan_app)
app.add_command(account_app)
app.add_command(category_app)


@app.command(name=config.CMD_TUI)
@click.pass_context
def cmd_tui(ctx: click.Context) -> None:
    """Buka aplikasi TUI interaktif."""
    state = _get_state(ctx)
    _execute(state, lambda: _launch_tui(state.get_service()))


@app.command(name=config.CMD_LOCATION)
@click.pass_context
def cmd_location(ctx: click.Context) -> None:
    """Tampilkan lokasi file database SQLite yang digunakan."""
    state = _get_state(ctx)
    resolved = resolve_db_path(state.db_path)
    if state.json_output:
        _emit_json({"db_path": str(resolved)})
    else:
        click.echo(str(resolved))


@app.command(name=config.CMD_RESET)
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
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        if not force:
            if state.json_output:
                raise InvalidInputError(
                    "Gunakan flag --force untuk mereset data dalam mode --json."
                )
            confirm = click.confirm(
                "Reset semua data? Semua transaksi, anggaran, tagihan, rencana, "
                "akun, dan kategori akan dihapus permanen.",
                default=False,
            )
            if not confirm:
                _console().print("[dim]Dibatalkan.[/dim]")
                return

        service.reset_all_data()
        if state.json_output:
            _emit_json({"reset": True})
            return
        _console().print("[green][OK][/green] Semua data berhasil direset.")

    _execute(state, run)


def _handle_income_or_expense(
    ctx: click.Context,
    tx_type: CategoryType,
    amount: str | None,
    note: str | None,
    tx_date: str | None,
    category: str | None,
    account: str | None,
) -> None:
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        missing: list[str] = []
        if amount is None or not amount.strip():
            missing.append("nominal")
        if category is None or not category.strip():
            missing.append("kategori")
        if note is None or not note.strip():
            missing.append("catatan")
        if tx_date is None:
            missing.append("tanggal")

        _announce_missing_fields(missing, state)

        resolved_amount = _prompt_amount_if_missing(amount)
        resolved_category = _prompt_category_if_missing(service, category, tx_type)
        resolved_note = _prompt_note_if_missing(note)
        resolved_date = _prompt_date_if_missing(service, tx_date)

        tx = service.record_transaction(
            tx_type,
            resolved_amount,
            resolved_note,
            resolved_date,
            account=account,
            category=resolved_category,
        )
        _print_saved_transaction(tx, service, state)

    _execute(state, run)


@app.command(name=config.CMD_OUT)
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
@click.pass_context
def cmd_out(
    ctx: click.Context,
    amount: str | None,
    note: str | None,
    tx_date: str | None,
    category: str | None,
    account: str | None,
) -> None:
    """Catat transaksi pengeluaran."""
    _handle_income_or_expense(ctx, "expense", amount, note, tx_date, category, account)


@app.command(name=config.CMD_IN)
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


@app.command(name=config.CMD_TF)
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
    state = _get_state(ctx)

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

        _announce_missing_fields(missing, state)

        resolved_amount = _prompt_amount_if_missing(amount)
        resolved_from = _prompt_account_if_missing(service, from_account, "Akun asal")
        resolved_to = _prompt_account_if_missing(service, to_account, "Akun tujuan")
        resolved_note = _prompt_note_if_missing(note)
        resolved_date = _prompt_date_if_missing(service, tx_date)

        tx = service.record_transaction(
            "transfer",
            resolved_amount,
            resolved_note,
            resolved_date,
            account=resolved_from,
            to_account=resolved_to,
        )
        _print_saved_transaction(tx, service, state)

    _execute(state, run)


@app.command(name=config.CMD_LOG)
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
) -> None:
    """Tampilkan riwayat transaksi dengan filter opsional."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        items = service.list_transactions(
            limit=limit,
            date_from=date_from,
            date_to=date_to,
            search=search,
            category=category,
            account=account,
            transaction_type=tx_type,
        )
        if state.json_output:
            _emit_json([serialize_transaction(item) for item in items])
            return
        if not items:
            _console().print("[dim]Belum ada transaksi yang cocok.[/dim]")
            return
        _console().print(
            render_transactions_table(items, f"Riwayat Transaksi ({len(items)})")
        )

    _execute(state, run)


@app.command(name=config.CMD_EDIT)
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
) -> None:
    """Perbarui data transaksi berdasarkan ID."""
    state = _get_state(ctx)

    def run() -> None:
        if all(
            val is None
            for val in (amount, note, tx_date, category, account, to_account)
        ):
            raise InvalidInputError(
                "Berikan minimal satu field untuk diubah "
                "(--amount, --note, -d, -c, -a, atau --to)."
            )
        service = state.get_service()
        updated = service.update_transaction(
            transaction_id,
            amount=amount,
            note=note,
            transaction_date=tx_date,
            category=category,
            account=account,
            to_account=to_account,
        )
        if state.json_output:
            _emit_json({"transaction": serialize_transaction(updated)})
            return
        _console().print(
            f"[green][OK][/green] Transaksi #{updated.id} diperbarui: "
            f"{format_rupiah(updated.amount)} | {updated.transaction_date.isoformat()} "
            f'| "{updated.note}"'
        )

    _execute(state, run)


@app.command(name=config.CMD_RM)
@click.argument("transaction_id", type=int)
@click.option("--force", "-f", is_flag=True, default=False, help="Hapus tanpa konfirmasi.")
@click.pass_context
def cmd_rm(
    ctx: click.Context,
    transaction_id: int,
    force: bool,
) -> None:
    """Hapus transaksi berdasarkan ID."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        existing = service.get_transaction(transaction_id)
        if not force:
            if state.json_output:
                raise InvalidInputError(
                    "Gunakan flag --force untuk menghapus dalam mode --json."
                )
            confirm = click.confirm(
                f"Hapus transaksi #{existing.id} ({existing.transaction_date.isoformat()} "
                f'{format_rupiah(existing.amount)} - "{existing.note}")?',
                default=False,
            )
            if not confirm:
                _console().print("[dim]Dibatalkan.[/dim]")
                return

        deleted = service.delete_transaction(transaction_id)
        if state.json_output:
            _emit_json({"deleted": serialize_transaction(deleted)})
            return
        _console().print(f"[green][OK][/green] Transaksi #{deleted.id} dihapus.")

    _execute(state, run)


@app.command(name=config.CMD_BALANCE)
@click.pass_context
def cmd_balance(ctx: click.Context) -> None:
    """Tampilkan saldo seluruh akun aktif dan total saldo."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        balances = service.get_account_balances(include_inactive=False)
        if state.json_output:
            _emit_json(
                {
                    "accounts": [serialize_account_balance(b) for b in balances],
                    "total_balance": sum(b.current_balance for b in balances),
                }
            )
            return
        _console().print(render_account_balances(balances))

    _execute(state, run)


@app.command(name=config.CMD_SUMMARY)
@click.option(
    "--month",
    "-m",
    default=None,
    help="Format YYYY-MM (default bulan ini).",
)
@click.pass_context
def cmd_summary(ctx: click.Context, month: str | None) -> None:
    """Tampilkan rekapitulasi kas, kategori, dan anggaran bulanan."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        target_month = parse_month(month, service.today())
        summary = service.get_monthly_summary(target_month)
        if state.json_output:
            _emit_json(serialize_monthly_summary(summary))
            return
        con = _console()
        is_current = target_month == start_of_month(service.today())
        con.print(render_monthly_summary(summary, show_forecast=is_current))
        con.print(render_category_breakdown(summary))
        if summary.budget_statuses:
            con.print(render_budgets_table(summary.budget_statuses))

    _execute(state, run)


# ----------------------------------------------------------------------
# Budget subcommands
# ----------------------------------------------------------------------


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
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        status = service.set_budget(category, limit_amount, month)
        if state.json_output:
            _emit_json(serialize_budget_status(status))
            return
        _console().print(
            f"[green][OK][/green] Anggaran {status.category_name} ({status.month}): "
            f"{format_rupiah(status.limit_amount)} (terpakai {status.usage_percent:.1f}%)"
        )

    _execute(state, run)


@budget_app.command("status")
@click.option("--month", "-m", default=None, help="Format YYYY-MM (default bulan ini).")
@click.pass_context
def cmd_budget_status(ctx: click.Context, month: str | None) -> None:
    """Lihat status pemakaian anggaran bulanan."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        statuses = service.list_budget_statuses(month)
        if state.json_output:
            _emit_json([serialize_budget_status(item) for item in statuses])
            return
        _console().print(render_budgets_table(statuses))

    _execute(state, run)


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
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        target_month = parse_month(month, service.today())
        removed_cat = service.remove_budget(category, target_month)
        month_key = format_month_key(target_month)
        if state.json_output:
            _emit_json({"category": removed_cat.name, "month": month_key})
            return
        _console().print(
            f"[green][OK][/green] Anggaran {removed_cat.name} untuk {month_key} dihapus."
        )

    _execute(state, run)


# ----------------------------------------------------------------------
# Recurring bill subcommands
# ----------------------------------------------------------------------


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
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        bill = service.add_recurring_bill(name, amount, category, due, account)
        if state.json_output:
            _emit_json(serialize_bill(bill))
            return
        _console().print(
            f"[green][OK][/green] Tagihan #{bill.id} '{bill.name}' "
            f"{format_rupiah(bill.amount)} (tgl {bill.due_day:02d}, "
            f"{bill.category_name}) ditambahkan."
        )

    _execute(state, run)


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
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        statuses = service.list_recurring_bills(month, include_inactive=show_all)
        if state.json_output:
            _emit_json([serialize_bill_status(item) for item in statuses])
            return
        _console().print(render_bills_table(statuses))

    _execute(state, run)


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
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        missing: list[str] = []
        if note is None or not note.strip():
            missing.append("catatan")
        if tx_date is None:
            missing.append("tanggal")
        _announce_missing_fields(missing, state)

        resolved_note = _prompt_note_if_missing(note, label="Catatan pembayaran")
        resolved_date = _prompt_date_if_missing(service, tx_date)

        tx = service.pay_recurring_bill(
            identifier,
            resolved_note,
            resolved_date,
            account=account,
            amount=amount,
        )
        _print_saved_transaction(tx, service, state)

    _execute(state, run)


@bill_app.command("toggle")
@click.argument("identifier")
@click.pass_context
def cmd_bill_toggle(ctx: click.Context, identifier: str) -> None:
    """Aktifkan atau nonaktifkan tagihan rutin."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        bill = service.toggle_recurring_bill(identifier)
        if state.json_output:
            _emit_json(serialize_bill(bill))
            return
        status_label = "aktif" if bill.is_active else "nonaktif"
        _console().print(
            f"[green][OK][/green] Tagihan '{bill.name}' sekarang {status_label}."
        )

    _execute(state, run)


# ----------------------------------------------------------------------
# Account subcommands
# ----------------------------------------------------------------------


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
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        acc = service.add_account(name, account_type, initial_balance)
        if state.json_output:
            _emit_json(serialize_account(acc))
            return
        _console().print(
            f"[green][OK][/green] Akun #{acc.id} '{acc.name}' ({acc.type}) "
            f"dengan saldo awal {format_rupiah(acc.initial_balance)} ditambahkan."
        )

    _execute(state, run)


@account_app.command("list")
@click.option("--all", "show_all", is_flag=True, default=False, help="Sertakan akun nonaktif.")
@click.pass_context
def cmd_account_list(ctx: click.Context, show_all: bool) -> None:
    """Tampilkan daftar akun beserta saldo saat ini."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        accounts = service.list_accounts(include_inactive=show_all)
        if state.json_output:
            _emit_json([serialize_account_balance(acc) for acc in accounts])
            return
        _console().print(render_account_balances(accounts, show_status=show_all))

    _execute(state, run)


@account_app.command("toggle")
@click.argument("identifier")
@click.pass_context
def cmd_account_toggle(ctx: click.Context, identifier: str) -> None:
    """Aktifkan atau nonaktifkan akun."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        acc = service.toggle_account(identifier)
        if state.json_output:
            _emit_json(serialize_account(acc))
            return
        status_label = "aktif" if acc.is_active else "nonaktif"
        _console().print(f"[green][OK][/green] Akun '{acc.name}' sekarang {status_label}.")

    _execute(state, run)


# ----------------------------------------------------------------------
# Category subcommands
# ----------------------------------------------------------------------


@category_app.command("add")
@click.argument("name")
@click.option(
    "--type",
    "category_type",
    type=click.Choice(config.CATEGORY_TYPES, case_sensitive=False),
    required=True,
    help="Tipe kategori: income atau expense.",
)
@click.pass_context
def cmd_category_add(
    ctx: click.Context,
    name: str,
    category_type: CategoryType,
) -> None:
    """Tambahkan kategori pemasukan atau pengeluaran baru."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        cat = service.add_category(name, category_type)
        if state.json_output:
            _emit_json(serialize_category(cat))
            return
        _console().print(
            f"[green][OK][/green] Kategori #{cat.id} '{cat.name}' ({cat.type}) ditambahkan."
        )

    _execute(state, run)


@category_app.command("list")
@click.option(
    "--type",
    "category_type",
    type=click.Choice(config.CATEGORY_TYPES, case_sensitive=False),
    default=None,
    help="Filter tipe: income atau expense.",
)
@click.option(
    "--all", "show_all", is_flag=True, default=False, help="Sertakan kategori nonaktif."
)
@click.pass_context
def cmd_category_list(
    ctx: click.Context,
    category_type: CategoryType | None,
    show_all: bool,
) -> None:
    """Tampilkan daftar kategori."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        categories = service.list_categories(
            category_type=category_type, include_inactive=show_all
        )
        if state.json_output:
            _emit_json([serialize_category(cat) for cat in categories])
            return
        _console().print(render_categories_table(categories))

    _execute(state, run)


@category_app.command("toggle")
@click.argument("identifier")
@click.option(
    "--type",
    "category_type",
    type=click.Choice(config.CATEGORY_TYPES, case_sensitive=False),
    default=None,
    help="Opsional filter tipe jika nama sama.",
)
@click.pass_context
def cmd_category_toggle(
    ctx: click.Context,
    identifier: str,
    category_type: CategoryType | None,
) -> None:
    """Aktifkan atau nonaktifkan kategori."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        cat = service.toggle_category(identifier, category_type=category_type)
        if state.json_output:
            _emit_json(serialize_category(cat))
            return
        status_label = "aktif" if cat.is_active else "nonaktif"
        _console().print(
            f"[green][OK][/green] Kategori '{cat.name}' ({cat.type}) sekarang {status_label}."
        )

    _execute(state, run)


# ----------------------------------------------------------------------
# Plan subcommands (Future Purchase Plans)
# ----------------------------------------------------------------------


@plan_app.command("groups")
@click.option(
    "--all",
    "show_all",
    is_flag=True,
    default=False,
    help="Sertakan grup yang diarsipkan.",
)
@click.pass_context
def cmd_plan_groups(ctx: click.Context, show_all: bool) -> None:
    """Tampilkan daftar grup plan pembelian beserta ringkasan budget."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        summaries = service.list_plan_group_summaries(include_archived=show_all)
        if state.json_output:
            _emit_json([serialize_plan_group_summary(item) for item in summaries])
            return
        _console().print(render_plan_groups_table(summaries))

    _execute(state, run)


@plan_group_app.command("add")
@click.argument("name")
@click.option("--desc", "--description", "description", default="", help="Deskripsi singkat grup.")
@click.option("--month", "-m", default=None, help="Target bulan (YYYY-MM).")
@click.option("--order", "sort_order", type=int, default=0, help="Urutan tampilan grup.")
@click.pass_context
def cmd_plan_group_add(
    ctx: click.Context,
    name: str,
    description: str,
    month: str | None,
    sort_order: int,
) -> None:
    """Buat grup baru untuk mengelompokkan rencana pembelian."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        group = service.add_plan_group(
            name,
            description=description,
            target_month=month,
            sort_order=sort_order,
        )
        if state.json_output:
            _emit_json(serialize_plan_group(group))
            return
        _console().print(
            f"[green][OK][/green] Grup plan #{group.id} '{group.name}' ditambahkan."
        )

    _execute(state, run)


@plan_group_app.command("edit")
@click.argument("identifier")
@click.option("--name", default=None, help="Nama grup baru.")
@click.option("--desc", "--description", "description", default=None, help="Deskripsi baru.")
@click.option("--month", "-m", default=None, help="Target bulan (YYYY-MM).")
@click.option("--clear-month", is_flag=True, default=False, help="Hapus target bulan.")
@click.option("--order", "sort_order", type=int, default=None, help="Urutan grup baru.")
@click.pass_context
def cmd_plan_group_edit(
    ctx: click.Context,
    identifier: str,
    name: str | None,
    description: str | None,
    month: str | None,
    clear_month: bool,
    sort_order: int | None,
) -> None:
    """Perbarui detail grup plan."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        updated = service.update_plan_group(
            identifier,
            name=name,
            description=description,
            target_month=month,
            clear_target_month=clear_month,
            sort_order=sort_order,
        )
        if state.json_output:
            _emit_json(serialize_plan_group(updated))
            return
        _console().print(
            f"[green][OK][/green] Grup plan #{updated.id} '{updated.name}' diperbarui."
        )

    _execute(state, run)


@plan_group_app.command("archive")
@click.argument("identifier")
@click.pass_context
def cmd_plan_group_archive(ctx: click.Context, identifier: str) -> None:
    """Arsipkan atau aktifkan kembali grup plan."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        group = service.toggle_plan_group_archive(identifier)
        if state.json_output:
            _emit_json(serialize_plan_group(group))
            return
        label = "diarsipkan" if group.is_archived else "diaktifkan kembali"
        _console().print(f"[green][OK][/green] Grup plan '{group.name}' {label}.")

    _execute(state, run)


@plan_group_app.command("rm")
@click.argument("identifier")
@click.option("--force", "-f", is_flag=True, default=False, help="Hapus tanpa konfirmasi.")
@click.pass_context
def cmd_plan_group_rm(
    ctx: click.Context,
    identifier: str,
    force: bool,
) -> None:
    """Hapus grup plan (item di dalamnya tetap tersimpan tanpa grup)."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        target = service.resolve_plan_group(
            identifier, include_archived=True, allow_none_fallback=False
        )
        assert target is not None
        if not force:
            if state.json_output:
                raise InvalidInputError(
                    "Gunakan flag --force untuk menghapus dalam mode --json."
                )
            if not click.confirm(
                f"Hapus grup '{target.name}'? Item di dalamnya tetap disimpan tanpa grup.",
                default=False,
            ):
                _console().print("[dim]Dibatalkan.[/dim]")
                return
        deleted = service.delete_plan_group(target.id)
        if state.json_output:
            _emit_json({"deleted": serialize_plan_group(deleted)})
            return
        _console().print(f"[green][OK][/green] Grup '{deleted.name}' dihapus.")

    _execute(state, run)


@plan_app.command("list")
@click.option("--group", "-g", default=None, help="Filter nama atau ID grup.")
@click.option(
    "--status",
    "-s",
    type=click.Choice(config.PLAN_STATUSES, case_sensitive=False),
    default=None,
    help="Filter status: planned, bought, skipped.",
)
@click.option(
    "--priority",
    "-p",
    type=click.Choice(config.PLAN_PRIORITIES, case_sensitive=False),
    default=None,
    help="Filter prioritas: low, medium, high.",
)
@click.option(
    "--cari", "--search", "search", default=None, help="Cari teks pada nama/catatan/grup."
)
@click.option(
    "--all",
    "show_all",
    is_flag=True,
    default=False,
    help="Sertakan grup yang diarsipkan.",
)
@click.pass_context
def cmd_plan_list(
    ctx: click.Context,
    group: str | None,
    status: PlanStatus | None,
    priority: PlanPriority | None,
    search: str | None,
    show_all: bool,
) -> None:
    """Tampilkan daftar rencana pembelian."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        plans = service.list_plans(
            group=group,
            status=status,
            priority=priority,
            search=search,
            include_archived_groups=show_all,
        )
        if state.json_output:
            _emit_json([serialize_plan(item) for item in plans])
            return
        _console().print(render_plans_table(plans))

    _execute(state, run)


@plan_app.command("add")
@click.argument("name")
@click.option("--group", "-g", default=None, help="Grup plan (default: Umum).")
@click.option("--min", "min_budget", default="0", help="Budget minimum, contoh: 200rb.")
@click.option("--max", "max_budget", default=None, help="Budget maksimum, contoh: 500rb.")
@click.option("--qty", "quantity", type=int, default=1, help="Jumlah barang.")
@click.option(
    "--priority",
    "-p",
    type=click.Choice(config.PLAN_PRIORITIES, case_sensitive=False),
    default="medium",
    help="Prioritas: low, medium, high.",
)
@click.option("-c", "--category", default=None, help="Kategori pengeluaran terkait.")
@click.option("-a", "--account", default=None, help="Akun sumber dana rencana.")
@click.option(
    "--target",
    "-d",
    "target_date",
    default=None,
    help="Target tanggal beli (YYYY-MM-DD / 19/11).",
)
@click.option("--url", default=None, help="Link pembelian awal (dijadikan utama).")
@click.option("--link-title", default="", help="Label toko untuk link awal.")
@click.option("--link-price", "listed_price", default=None, help="Harga tertera pada link awal.")
@click.option("--note", default="", help="Catatan tambahan.")
@click.pass_context
def cmd_plan_add(
    ctx: click.Context,
    name: str,
    group: str | None,
    min_budget: str,
    max_budget: str | None,
    quantity: int,
    priority: PlanPriority,
    category: str | None,
    account: str | None,
    target_date: str | None,
    url: str | None,
    link_title: str,
    listed_price: str | None,
    note: str,
) -> None:
    """Tambahkan rencana pembelian masa mendatang."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        plan = service.add_plan(
            name,
            group=group,
            quantity=quantity,
            min_budget=min_budget,
            max_budget=max_budget,
            priority=priority,
            category=category,
            account=account,
            target_date=target_date,
            note=note,
            initial_url=url,
            link_title=link_title,
            listed_price=listed_price,
        )
        if state.json_output:
            links = service.list_plan_links(plan.id)
            _emit_json(serialize_plan(plan, links=links))
            return
        budget_str = format_budget_range(plan.min_budget, plan.max_budget)
        _console().print(
            f"[green][OK][/green] Plan #{plan.id} '{plan.name}' "
            f"[{plan.group_name or 'Tanpa Grup'}] | Budget {budget_str}"
        )

    _execute(state, run)


@plan_app.command("show")
@click.argument("identifier")
@click.pass_context
def cmd_plan_show(ctx: click.Context, identifier: str) -> None:
    """Tampilkan detail lengkap plan beserta semua link pembelian."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        plan = service.get_plan(identifier)
        links = service.list_plan_links(plan.id)
        if state.json_output:
            _emit_json(serialize_plan(plan, links=links))
            return
        con = _console()
        con.print(render_plan_detail(plan))
        con.print(render_plan_links_table(links))

    _execute(state, run)


@plan_app.command("edit")
@click.argument("identifier")
@click.option("--group", "-g", default=None, help="Grup baru.")
@click.option("--name", default=None, help="Nama item baru.")
@click.option("--qty", "quantity", type=int, default=None, help="Jumlah baru.")
@click.option("--min", "min_budget", default=None, help="Budget minimum baru.")
@click.option("--max", "max_budget", default=None, help="Budget maksimum baru.")
@click.option("--clear-max", is_flag=True, default=False, help="Hapus batas max budget.")
@click.option(
    "--priority",
    "-p",
    type=click.Choice(config.PLAN_PRIORITIES, case_sensitive=False),
    default=None,
    help="Prioritas baru.",
)
@click.option("-c", "--category", default=None, help="Kategori baru.")
@click.option("-a", "--account", default=None, help="Akun baru.")
@click.option("--target", "-d", "target_date", default=None, help="Target tanggal baru.")
@click.option("--note", default=None, help="Catatan baru.")
@click.pass_context
def cmd_plan_edit(
    ctx: click.Context,
    identifier: str,
    group: str | None,
    name: str | None,
    quantity: int | None,
    min_budget: str | None,
    max_budget: str | None,
    clear_max: bool,
    priority: PlanPriority | None,
    category: str | None,
    account: str | None,
    target_date: str | None,
    note: str | None,
) -> None:
    """Perbarui detail rencana pembelian."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        updated = service.update_plan(
            identifier,
            group=group,
            name=name,
            quantity=quantity,
            min_budget=min_budget,
            max_budget=max_budget,
            clear_max_budget=clear_max,
            priority=priority,
            category=category,
            account=account,
            target_date=target_date,
            note=note,
        )
        if state.json_output:
            _emit_json(serialize_plan(updated))
            return
        _console().print(
            f"[green][OK][/green] Plan #{updated.id} '{updated.name}' diperbarui."
        )

    _execute(state, run)


@plan_app.command("buy")
@click.argument("identifier")
@click.option("--price", default=None, help="Harga aktual waktu beli.")
@click.option(
    "-d",
    "--date",
    "purchased_at",
    default="",
    help="Tanggal pembelian (default hari ini).",
)
@click.option(
    "--catat",
    "--record",
    "record_expense",
    is_flag=True,
    default=False,
    help="Catat otomatis sebagai transaksi pengeluaran.",
)
@click.option(
    "-a", "--account", default=None, help="Akun pembayaran saat dicatat ke transaksi."
)
@click.option(
    "-c", "--category", default=None, help="Kategori pengeluaran saat dicatat ke transaksi."
)
@click.option("--note", default=None, help="Catatan pembelian.")
@click.pass_context
def cmd_plan_buy(
    ctx: click.Context,
    identifier: str,
    price: str | None,
    purchased_at: str,
    record_expense: bool,
    account: str | None,
    category: str | None,
    note: str | None,
) -> None:
    """Tandai plan sudah dibeli beserta harga waktu beli."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        updated = service.mark_plan_bought(
            identifier,
            actual_price=price,
            purchased_at=purchased_at,
            record_expense=record_expense,
            account=account,
            category=category,
            note=note,
        )
        if state.json_output:
            _emit_json(serialize_plan(updated))
            return
        price_str = (
            format_rupiah(updated.actual_price)
            if updated.actual_price is not None
            else "-"
        )
        tx_suffix = (
            f" | Transaksi #{updated.transaction_id}"
            if updated.transaction_id is not None
            else ""
        )
        _console().print(
            f"[green][OK][/green] Plan #{updated.id} '{updated.name}' ditandai DIBELI | "
            f"Harga: {price_str}{tx_suffix}"
        )

    _execute(state, run)


@plan_app.command("skip")
@click.argument("identifier")
@click.option("--note", default=None, help="Alasan tidak jadi dibeli.")
@click.pass_context
def cmd_plan_skip(ctx: click.Context, identifier: str, note: str | None) -> None:
    """Tandai plan tidak jadi dibeli (batal)."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        updated = service.mark_plan_skipped(identifier, note=note)
        if state.json_output:
            _emit_json(serialize_plan(updated))
            return
        _console().print(
            f"[green][OK][/green] Plan #{updated.id} '{updated.name}' ditandai BATAL."
        )

    _execute(state, run)


@plan_app.command("reopen")
@click.argument("identifier")
@click.pass_context
def cmd_plan_reopen(ctx: click.Context, identifier: str) -> None:
    """Kembalikan status plan menjadi rencana (planned)."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        updated = service.reopen_plan(identifier)
        if state.json_output:
            _emit_json(serialize_plan(updated))
            return
        _console().print(
            f"[green][OK][/green] Plan #{updated.id} '{updated.name}' kembali ke status RENCANA."
        )

    _execute(state, run)


@plan_app.command("rm")
@click.argument("identifier")
@click.option("--force", "-f", is_flag=True, default=False, help="Hapus tanpa konfirmasi.")
@click.pass_context
def cmd_plan_rm(ctx: click.Context, identifier: str, force: bool) -> None:
    """Hapus rencana pembelian beserta seluruh link-nya."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        target = service.get_plan(identifier)
        if not force:
            if state.json_output:
                raise InvalidInputError(
                    "Gunakan flag --force untuk menghapus dalam mode --json."
                )
            if not click.confirm(f"Hapus plan #{target.id} '{target.name}'?", default=False):
                _console().print("[dim]Dibatalkan.[/dim]")
                return
        deleted = service.delete_plan(target.id)
        if state.json_output:
            _emit_json({"deleted": serialize_plan(deleted)})
            return
        _console().print(f"[green][OK][/green] Plan #{deleted.id} dihapus.")

    _execute(state, run)


@plan_link_app.command("list")
@click.argument("plan")
@click.pass_context
def cmd_plan_link_list(ctx: click.Context, plan: str) -> None:
    """Tampilkan semua link pembelian untuk sebuah plan."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        links = service.list_plan_links(plan)
        if state.json_output:
            _emit_json([serialize_plan_link(link) for link in links])
            return
        _console().print(render_plan_links_table(links))

    _execute(state, run)


@plan_link_app.command("add")
@click.argument("plan")
@click.argument("url")
@click.option("--title", "-t", default="", help="Label toko.")
@click.option("--price", "listed_price", default=None, help="Harga tertera di link.")
@click.option("--primary", "is_primary", is_flag=True, default=False, help="Jadikan link utama.")
@click.pass_context
def cmd_plan_link_add(
    ctx: click.Context,
    plan: str,
    url: str,
    title: str,
    listed_price: str | None,
    is_primary: bool,
) -> None:
    """Tambahkan link pembelian ke plan."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        link = service.add_plan_link(
            plan,
            url,
            title=title,
            listed_price=listed_price,
            is_primary=is_primary,
        )
        if state.json_output:
            _emit_json(serialize_plan_link(link))
            return
        _console().print(
            f"[green][OK][/green] Link #{link.id} ditambahkan ke plan #{link.plan_id}."
        )

    _execute(state, run)


@plan_link_app.command("primary")
@click.argument("link_id", type=int)
@click.pass_context
def cmd_plan_link_primary(ctx: click.Context, link_id: int) -> None:
    """Jadikan link pembelian tertentu sebagai link utama."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        link = service.set_primary_plan_link(link_id)
        if state.json_output:
            _emit_json(serialize_plan_link(link))
            return
        _console().print(
            f"[green][OK][/green] Link #{link.id} dijadikan link utama."
        )

    _execute(state, run)


@plan_link_app.command("rm")
@click.argument("link_id", type=int)
@click.pass_context
def cmd_plan_link_rm(ctx: click.Context, link_id: int) -> None:
    """Hapus link pembelian."""
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        deleted = service.delete_plan_link(link_id)
        if state.json_output:
            _emit_json({"deleted": serialize_plan_link(deleted)})
            return
        _console().print(f"[green][OK][/green] Link #{deleted.id} dihapus.")

    _execute(state, run)


# ----------------------------------------------------------------------
# Export command
# ----------------------------------------------------------------------


@app.command(name=config.CMD_EXPORT)
@click.option(
    "-o",
    "--output",
    type=click.Path(path_type=Path),
    default=None,
    help="Path file output.",
)
@click.option("-f", "--format", "fmt", default=None, help="Format output: csv, xlsx, atau json.")
@click.option("--limit", "-n", type=int, default=None, help="Batasi jumlah transaksi.")
@click.option("--from", "date_from", default=None, help="Tanggal awal (YYYY-MM-DD).")
@click.option("--to", "date_to", default=None, help="Tanggal akhir (YYYY-MM-DD).")
@click.option("--cari", "--search", "search", default=None, help="Filter teks pencarian.")
@click.option("-c", "--category", default=None, help="Filter kategori.")
@click.option("-a", "--account", default=None, help="Filter akun.")
@click.option("-m", "--month", default=None, help="Filter satu bulan (YYYY-MM).")
@click.option("--force", is_flag=True, default=False, help="Timpa file output jika sudah ada.")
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
    state = _get_state(ctx)

    def run() -> None:
        service = state.get_service()
        if month is not None and (date_from is not None or date_to is not None):
            raise InvalidInputError(
                "Gunakan --month atau kombinasi --from/--to secara terpisah."
            )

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
                _emit_json(
                    {
                        "format": resolved_fmt,
                        "path": str(written_path),
                        "count": len(items),
                    }
                )
            else:
                _console(stderr=True).print(
                    f"[green][OK][/green] {len(items)} transaksi diekspor ke {written_path}"
                )

    _execute(state, run)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning a process exit code."""
    try:
        result = app(
            args=list(argv) if argv is not None else None,
            prog_name=config.APP_NAME,
            standalone_mode=False,
        )
        return int(result) if isinstance(result, int) else 0
    except click.exceptions.Exit as err:
        return err.exit_code
    except click.ClickException as err:
        _console(stderr=True).print(f"[bold red][ERR][/bold red] {err.format_message()}")
        return err.exit_code
    except click.Abort:
        return 130
    except KeyboardInterrupt:
        return 130
    except NgkosError as err:
        _console(stderr=True).print(f"[bold red][ERR][/bold red] {err}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
