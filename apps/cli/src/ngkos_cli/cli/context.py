"""Shared CLI context, Click group customization, and output/error helpers."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NoReturn

import click
from rich.console import Console

from ngkos_cli import config
from ngkos_cli.exceptions import InvalidInputError, NgkosError
from ngkos_cli.services.transactions import ServiceNgkos

__all__ = (
    "HELP_CONTEXT_SETTINGS",
    "CliState",
    "NgkosClickGroup",
    "confirm_destructive",
    "console",
    "emit_json",
    "execute",
    "fail",
    "get_state",
    "launch_tui",
)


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

HELP_CONTEXT_SETTINGS: dict[str, Any] = {"help_option_names": ["-h", "--help"]}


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


def console(stderr: bool = False) -> Console:
    """Create a Rich console targeting stdout or stderr."""
    return Console(stderr=stderr)


def get_state(ctx: click.Context) -> CliState:
    """Retrieve or initialize `CliState` on the Click context."""
    obj = ctx.obj
    if isinstance(obj, CliState):
        return obj
    state = CliState()
    ctx.obj = state
    return state


def emit_json(data: Any) -> None:
    """Print a successful JSON response envelope."""
    click.echo(json.dumps({"ok": True, "data": data}, ensure_ascii=False, indent=2))


def fail(message: str, state: CliState, exit_code: int = 1) -> NoReturn:
    """Emit an error message (JSON or Rich) and exit via Click."""
    if state.json_output:
        click.echo(
            json.dumps({"ok": False, "error": message}, ensure_ascii=False),
            err=True,
        )
    else:
        console(stderr=True).print(f"[bold red][ERR][/bold red] {message}")
    raise click.exceptions.Exit(exit_code)


def execute(state: CliState, action: Callable[[], None]) -> None:
    """Run a CLI action and convert `NgkosError` to formatted CLI failure."""
    try:
        action()
    except NgkosError as err:
        fail(str(err), state, exit_code=1)


def confirm_destructive(
    message: str,
    *,
    force: bool,
    state: CliState,
) -> bool:
    """Confirm a destructive action unless `--force` is passed."""
    if force:
        return True
    if state.json_output:
        raise InvalidInputError("Gunakan flag --force untuk menghapus dalam mode --json.")
    if not click.confirm(message, default=False):
        console().print("[dim]Dibatalkan.[/dim]")
        return False
    return True


def launch_tui(service: ServiceNgkos) -> None:
    """Lazily import and launch the Textual TUI application."""
    from ngkos_cli.tui.app import NgkosApp

    NgkosApp(service).run()
