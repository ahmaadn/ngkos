"""Category CLI subcommands."""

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
from ngkos_cli.cli.render import render_categories_table
from ngkos_cli.config import CategoryType
from ngkos_cli.services.export import serialize_category

__all__ = ("category_app",)


@click.group(
    name=config.CMD_CATEGORY,
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=HELP_CONTEXT_SETTINGS,
    help="Kelola master data kategori pemasukan dan pengeluaran.",
)
def category_app() -> None:
    """Grup perintah kategori."""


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
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        cat = service.add_category(name, category_type)
        if state.json_output:
            emit_json(serialize_category(cat))
            return
        console().print(
            f"[green][OK][/green] Kategori #{cat.id} '{cat.name}' ({cat.type}) ditambahkan."
        )

    execute(state, run)


@category_app.command("list")
@click.option(
    "--type",
    "category_type",
    type=click.Choice(config.CATEGORY_TYPES, case_sensitive=False),
    default=None,
    help="Filter tipe: income atau expense.",
)
@click.option(
    "--all",
    "show_all",
    is_flag=True,
    default=False,
    help="Sertakan kategori nonaktif.",
)
@click.pass_context
def cmd_category_list(
    ctx: click.Context,
    category_type: CategoryType | None,
    show_all: bool,
) -> None:
    """Tampilkan daftar kategori."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        categories = service.list_categories(category_type=category_type, include_inactive=show_all)
        if state.json_output:
            emit_json([serialize_category(cat) for cat in categories])
            return
        console().print(render_categories_table(categories))

    execute(state, run)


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
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        cat = service.toggle_category(identifier, category_type=category_type)
        if state.json_output:
            emit_json(serialize_category(cat))
            return
        status_label = "aktif" if cat.is_active else "nonaktif"
        console().print(
            f"[green][OK][/green] Kategori '{cat.name}' ({cat.type}) sekarang {status_label}."
        )

    execute(state, run)
