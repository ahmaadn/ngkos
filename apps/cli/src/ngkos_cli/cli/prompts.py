"""Interactive CLI prompt helpers and transaction confirmation output."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ngkos_cli import config
from ngkos_cli.cli.context import CliState, console, emit_json, fail
from ngkos_cli.cli.parser import parse_amount, parse_date
from ngkos_cli.config import CategoryType
from ngkos_cli.domain.models import Transaction
from ngkos_cli.exceptions import InvalidInputError
from ngkos_cli.services.export import serialize_budget_status, serialize_transaction
from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.utils.formatting import format_rupiah

__all__ = (
    "announce_missing_fields",
    "join_indonesian_list",
    "print_saved_transaction",
    "prompt_account_if_missing",
    "prompt_amount_if_missing",
    "prompt_category_if_missing",
    "prompt_date_if_missing",
    "prompt_note_if_missing",
    "prompt_value",
)


def join_indonesian_list(items: Sequence[str]) -> str:
    """Join items using Indonesian conjunctions."""
    if len(items) <= 1:
        return items[0] if items else ""
    if len(items) == 2:
        return f"{items[0]} dan {items[1]}"
    return f"{', '.join(items[:-1])}, dan {items[-1]}"


def prompt_value(label: str, *, default: str | None = None) -> str:
    """Prompt the user for a single line of input."""
    suffix = f" [{default}]" if default is not None else ""
    prompt_text = f"> {label}{suffix} : "
    try:
        raw = input(prompt_text)
    except EOFError as err:
        raise InvalidInputError(f"Input '{label}' dibatalkan.") from err
    if not raw.strip() and default is not None:
        return default
    return raw


def prompt_amount_if_missing(raw_amount: str | None) -> str:
    """Validate or interactively prompt for a transaction amount."""
    if raw_amount is not None and raw_amount.strip():
        parse_amount(raw_amount)
        return raw_amount
    while True:
        entered = prompt_value("Nominal")
        try:
            parse_amount(entered)
            return entered
        except InvalidInputError as err:
            console(stderr=True).print(f"[red]! {err}[/red]")


def prompt_category_if_missing(
    service: ServiceNgkos,
    raw_category: str | None,
    category_type: CategoryType,
) -> str:
    """Validate or interactively prompt for a category."""
    if raw_category is not None and raw_category.strip():
        service.resolve_category(raw_category, category_type, active_only=True)
        return raw_category
    categories = service.list_categories(category_type=category_type, include_inactive=False)
    options = ", ".join(c.name for c in categories)
    console().print(f"[dim]Pilihan kategori: {options}[/dim]")
    while True:
        entered = prompt_value("Kategori")
        try:
            service.resolve_category(entered, category_type, active_only=True)
            return entered
        except InvalidInputError as err:
            console(stderr=True).print(f"[red]! {err}[/red]")


def prompt_account_if_missing(
    service: ServiceNgkos,
    raw_account: str | None,
    label: str,
) -> str:
    """Validate or interactively prompt for an account."""
    if raw_account is not None and raw_account.strip():
        service.resolve_account(raw_account, active_only=True)
        return raw_account
    accounts = service.list_accounts(include_inactive=False)
    options = ", ".join(acc.name for acc in accounts)
    console().print(f"[dim]Pilihan akun: {options}[/dim]")
    while True:
        entered = prompt_value(label)
        try:
            service.resolve_account(entered, active_only=True)
            return entered
        except InvalidInputError as err:
            console(stderr=True).print(f"[red]! {err}[/red]")


def prompt_note_if_missing(raw_note: str | None, label: str = "Catatan transaksi") -> str:
    """Validate or interactively prompt for a non-empty note."""
    if raw_note is not None and raw_note.strip():
        return raw_note.strip()
    while True:
        entered = prompt_value(label).strip()
        if entered:
            return entered
        console(stderr=True).print("[red]! Catatan tidak boleh kosong.[/red]")


def prompt_date_if_missing(service: ServiceNgkos, raw_date: str | None) -> str:
    """Validate or interactively prompt for a date."""
    if raw_date is not None:
        parse_date(raw_date, service.today())
        return raw_date
    today_str = service.today().isoformat()
    while True:
        entered = prompt_value("Tanggal", default=today_str)
        try:
            parse_date(entered, service.today())
            return entered
        except InvalidInputError as err:
            console(stderr=True).print(f"[red]! {err}[/red]")


def announce_missing_fields(missing: Sequence[str], state: CliState) -> None:
    """Warn in interactive mode or fail in `--json` mode when required fields are omitted."""
    if not missing:
        return
    joined = join_indonesian_list(missing).capitalize()
    if state.json_output:
        fail(f"{joined} wajib diisi saat menggunakan mode --json.", state)
    console().print(f"[yellow]! {joined} wajib diisi.[/yellow]")


def print_saved_transaction(
    tx: Transaction,
    service: ServiceNgkos,
    state: CliState,
) -> None:
    """Render a newly saved transaction and any triggered budget alert."""
    if state.json_output:
        budget_status = (
            service.get_budget_alert(tx.category_id, tx.transaction_date)
            if tx.type == "expense"
            else None
        )
        payload: dict[str, Any] = {"transaction": serialize_transaction(tx)}
        if budget_status is not None:
            payload["budget"] = serialize_budget_status(budget_status)
        emit_json(payload)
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

    console().print(
        f"[green][OK][/green] Tersimpan: {label} {format_rupiah(tx.amount)} | "
        f'{tx.transaction_date.isoformat()} | {detail}{extra} | "{tx.note}"'
    )

    if tx.type == "expense" and tx.category_id is not None:
        budget_status = service.get_budget_alert(tx.category_id, tx.transaction_date)
        if budget_status is not None:
            if budget_status.usage_percent >= 100.0:
                console().print(
                    f"[bold red][!] Anggaran {budget_status.category_name} terlampaui: "
                    f"{format_rupiah(budget_status.spent_amount)} / "
                    f"{format_rupiah(budget_status.limit_amount)} "
                    f"({budget_status.usage_percent:.1f}%)[/bold red]"
                )
            elif budget_status.usage_percent >= config.BUDGET_WARNING_PERCENT:
                console().print(
                    f"[yellow][!] Anggaran {budget_status.category_name} mendekati batas: "
                    f"{budget_status.usage_percent:.1f}% terpakai "
                    f"(sisa {format_rupiah(budget_status.remaining_amount)})[/yellow]"
                )
