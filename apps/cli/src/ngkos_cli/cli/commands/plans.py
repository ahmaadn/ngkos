"""Future purchase plans, groups, and purchase links CLI subcommands."""

from __future__ import annotations

import click

from ngkos_cli import config
from ngkos_cli.cli.context import (
    HELP_CONTEXT_SETTINGS,
    NgkosClickGroup,
    confirm_destructive,
    console,
    emit_json,
    execute,
    get_state,
)
from ngkos_cli.cli.render import (
    format_budget_range,
    render_plan_detail,
    render_plan_groups_table,
    render_plan_links_table,
    render_plans_table,
)
from ngkos_cli.config import PlanPriority, PlanStatus
from ngkos_cli.services.export import (
    serialize_plan,
    serialize_plan_group,
    serialize_plan_group_summary,
    serialize_plan_link,
)
from ngkos_cli.utils.formatting import format_rupiah

__all__ = ("plan_app",)


@click.group(
    name=config.CMD_PLAN,
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=HELP_CONTEXT_SETTINGS,
    help="Kelola rencana pembelian masa mendatang (grup, budget min-max, link, status).",
)
def plan_app() -> None:
    """Grup perintah rencana pembelian."""


@click.group(
    name="group",
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=HELP_CONTEXT_SETTINGS,
    help="Kelola grup rencana pembelian.",
)
def plan_group_app() -> None:
    """Grup perintah grup plan."""


@click.group(
    name="link",
    cls=NgkosClickGroup,
    no_args_is_help=True,
    context_settings=HELP_CONTEXT_SETTINGS,
    help="Kelola link pembelian pada plan.",
)
def plan_link_app() -> None:
    """Grup perintah link pembelian plan."""


plan_app.add_command(plan_group_app)
plan_app.add_command(plan_link_app)


# ----------------------------------------------------------------------
# Plan group commands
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
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        summaries = service.list_plan_group_summaries(include_archived=show_all)
        if state.json_output:
            emit_json([serialize_plan_group_summary(item) for item in summaries])
            return
        console().print(render_plan_groups_table(summaries))

    execute(state, run)


@plan_group_app.command("add")
@click.argument("name")
@click.option(
    "--desc",
    "--description",
    "description",
    default="",
    help="Deskripsi singkat grup.",
)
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
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        group = service.add_plan_group(
            name,
            description=description,
            target_month=month,
            sort_order=sort_order,
        )
        if state.json_output:
            emit_json(serialize_plan_group(group))
            return
        console().print(f"[green][OK][/green] Grup plan #{group.id} '{group.name}' ditambahkan.")

    execute(state, run)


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
    state = get_state(ctx)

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
            emit_json(serialize_plan_group(updated))
            return
        console().print(f"[green][OK][/green] Grup plan #{updated.id} '{updated.name}' diperbarui.")

    execute(state, run)


@plan_group_app.command("archive")
@click.argument("identifier")
@click.pass_context
def cmd_plan_group_archive(ctx: click.Context, identifier: str) -> None:
    """Arsipkan atau aktifkan kembali grup plan."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        group = service.toggle_plan_group_archive(identifier)
        if state.json_output:
            emit_json(serialize_plan_group(group))
            return
        label = "diarsipkan" if group.is_archived else "diaktifkan kembali"
        console().print(f"[green][OK][/green] Grup plan '{group.name}' {label}.")

    execute(state, run)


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
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        target = service.resolve_plan_group(
            identifier, include_archived=True, allow_none_fallback=False
        )
        assert target is not None
        confirmed = confirm_destructive(
            f"Hapus grup '{target.name}'? Item di dalamnya tetap disimpan tanpa grup.",
            force=force,
            state=state,
        )
        if not confirmed:
            return
        deleted = service.delete_plan_group(target.id)
        if state.json_output:
            emit_json({"deleted": serialize_plan_group(deleted)})
            return
        console().print(f"[green][OK][/green] Grup '{deleted.name}' dihapus.")

    execute(state, run)


# ----------------------------------------------------------------------
# Plan item commands
# ----------------------------------------------------------------------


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
    "--cari",
    "--search",
    "search",
    default=None,
    help="Cari teks pada nama/catatan/grup.",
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
    state = get_state(ctx)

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
            emit_json([serialize_plan(item) for item in plans])
            return
        console().print(render_plans_table(plans))

    execute(state, run)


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
@click.option(
    "--link-price",
    "listed_price",
    default=None,
    help="Harga tertera pada link awal.",
)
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
    state = get_state(ctx)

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
            emit_json(serialize_plan(plan, links=links))
            return
        budget_str = format_budget_range(plan.min_budget, plan.max_budget)
        console().print(
            f"[green][OK][/green] Plan #{plan.id} '{plan.name}' "
            f"[{plan.group_name or 'Tanpa Grup'}] | Budget {budget_str}"
        )

    execute(state, run)


@plan_app.command("show")
@click.argument("identifier")
@click.pass_context
def cmd_plan_show(ctx: click.Context, identifier: str) -> None:
    """Tampilkan detail lengkap plan beserta semua link pembelian."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        plan = service.get_plan(identifier)
        links = service.list_plan_links(plan.id)
        if state.json_output:
            emit_json(serialize_plan(plan, links=links))
            return
        con = console()
        con.print(render_plan_detail(plan))
        con.print(render_plan_links_table(links))

    execute(state, run)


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
    state = get_state(ctx)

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
            emit_json(serialize_plan(updated))
            return
        console().print(f"[green][OK][/green] Plan #{updated.id} '{updated.name}' diperbarui.")

    execute(state, run)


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
    "-a",
    "--account",
    default=None,
    help="Akun pembayaran saat dicatat ke transaksi.",
)
@click.option(
    "-c",
    "--category",
    default=None,
    help="Kategori pengeluaran saat dicatat ke transaksi.",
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
    state = get_state(ctx)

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
            emit_json(serialize_plan(updated))
            return
        price_str = format_rupiah(updated.actual_price) if updated.actual_price is not None else "-"
        tx_suffix = (
            f" | Transaksi #{updated.transaction_id}" if updated.transaction_id is not None else ""
        )
        console().print(
            f"[green][OK][/green] Plan #{updated.id} '{updated.name}' ditandai DIBELI | "
            f"Harga: {price_str}{tx_suffix}"
        )

    execute(state, run)


@plan_app.command("skip")
@click.argument("identifier")
@click.option("--note", default=None, help="Alasan tidak jadi dibeli.")
@click.pass_context
def cmd_plan_skip(ctx: click.Context, identifier: str, note: str | None) -> None:
    """Tandai plan tidak jadi dibeli (batal)."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        updated = service.mark_plan_skipped(identifier, note=note)
        if state.json_output:
            emit_json(serialize_plan(updated))
            return
        console().print(f"[green][OK][/green] Plan #{updated.id} '{updated.name}' ditandai BATAL.")

    execute(state, run)


@plan_app.command("reopen")
@click.argument("identifier")
@click.pass_context
def cmd_plan_reopen(ctx: click.Context, identifier: str) -> None:
    """Kembalikan status plan menjadi rencana (planned)."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        updated = service.reopen_plan(identifier)
        if state.json_output:
            emit_json(serialize_plan(updated))
            return
        console().print(
            f"[green][OK][/green] Plan #{updated.id} '{updated.name}' kembali ke status RENCANA."
        )

    execute(state, run)


@plan_app.command("rm")
@click.argument("identifier")
@click.option("--force", "-f", is_flag=True, default=False, help="Hapus tanpa konfirmasi.")
@click.pass_context
def cmd_plan_rm(ctx: click.Context, identifier: str, force: bool) -> None:
    """Hapus rencana pembelian beserta seluruh link-nya."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        target = service.get_plan(identifier)
        confirmed = confirm_destructive(
            f"Hapus plan #{target.id} '{target.name}'?",
            force=force,
            state=state,
        )
        if not confirmed:
            return
        deleted = service.delete_plan(target.id)
        if state.json_output:
            emit_json({"deleted": serialize_plan(deleted)})
            return
        console().print(f"[green][OK][/green] Plan #{deleted.id} dihapus.")

    execute(state, run)


# ----------------------------------------------------------------------
# Plan link commands
# ----------------------------------------------------------------------


@plan_link_app.command("list")
@click.argument("plan")
@click.pass_context
def cmd_plan_link_list(ctx: click.Context, plan: str) -> None:
    """Tampilkan semua link pembelian untuk sebuah plan."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        links = service.list_plan_links(plan)
        if state.json_output:
            emit_json([serialize_plan_link(link) for link in links])
            return
        console().print(render_plan_links_table(links))

    execute(state, run)


@plan_link_app.command("add")
@click.argument("plan")
@click.argument("url")
@click.option("--title", "-t", default="", help="Label toko.")
@click.option("--price", "listed_price", default=None, help="Harga tertera di link.")
@click.option(
    "--primary",
    "is_primary",
    is_flag=True,
    default=False,
    help="Jadikan link utama.",
)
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
    state = get_state(ctx)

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
            emit_json(serialize_plan_link(link))
            return
        console().print(f"[green][OK][/green] Link #{link.id} ditambahkan ke plan #{link.plan_id}.")

    execute(state, run)


@plan_link_app.command("primary")
@click.argument("link_id", type=int)
@click.pass_context
def cmd_plan_link_primary(ctx: click.Context, link_id: int) -> None:
    """Jadikan link pembelian tertentu sebagai link utama."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        link = service.set_primary_plan_link(link_id)
        if state.json_output:
            emit_json(serialize_plan_link(link))
            return
        console().print(f"[green][OK][/green] Link #{link.id} dijadikan link utama.")

    execute(state, run)


@plan_link_app.command("rm")
@click.argument("link_id", type=int)
@click.pass_context
def cmd_plan_link_rm(ctx: click.Context, link_id: int) -> None:
    """Hapus link pembelian."""
    state = get_state(ctx)

    def run() -> None:
        service = state.get_service()
        deleted = service.delete_plan_link(link_id)
        if state.json_output:
            emit_json({"deleted": serialize_plan_link(deleted)})
            return
        console().print(f"[green][OK][/green] Link #{deleted.id} dihapus.")

    execute(state, run)
