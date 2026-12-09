"""Click-based CLI entry point for ngkos."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

import click

from ngkos_cli import config
from ngkos_cli.cli.commands.registry import register_commands
from ngkos_cli.cli.context import (
    HELP_CONTEXT_SETTINGS,
    CliState,
    NgkosClickGroup,
    console,
    execute,
    launch_tui,
)
from ngkos_cli.exceptions import NgkosError

__all__ = ("app", "main")


def _version_callback(ctx: click.Context, _param: click.Parameter, value: bool) -> None:
    if not value or ctx.resilient_parsing:
        return
    click.echo(f"{config.APP_NAME} {config.APP_VERSION}")
    ctx.exit(0)


@click.group(
    name=config.APP_NAME,
    cls=NgkosClickGroup,
    invoke_without_command=True,
    context_settings=HELP_CONTEXT_SETTINGS,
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
        execute(state, lambda: launch_tui(state.get_service()))


register_commands(app)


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
        console(stderr=True).print(f"[bold red][ERR][/bold red] {err.format_message()}")
        return err.exit_code
    except (click.Abort, KeyboardInterrupt):
        return 130
    except NgkosError as err:
        console(stderr=True).print(f"[bold red][ERR][/bold red] {err}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
