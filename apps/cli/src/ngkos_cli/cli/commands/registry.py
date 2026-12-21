"""CLI command registration."""

import click

from ngkos_cli.cli.commands.accounts import account_app
from ngkos_cli.cli.commands.backup import backup_app
from ngkos_cli.cli.commands.bills import bill_app
from ngkos_cli.cli.commands.budgets import budget_app
from ngkos_cli.cli.commands.categories import category_app
from ngkos_cli.cli.commands.export import cmd_export
from ngkos_cli.cli.commands.plans import plan_app
from ngkos_cli.cli.commands.system import register_system_commands
from ngkos_cli.cli.commands.tracks import track_app
from ngkos_cli.cli.commands.transactions import register_transaction_commands


def register_commands(root: click.Group) -> None:
    """Attach all top-level commands and subcommand groups to `root`."""
    register_system_commands(root)
    register_transaction_commands(root)
    root.add_command(budget_app)
    root.add_command(bill_app)
    root.add_command(plan_app)
    root.add_command(track_app)
    root.add_command(account_app)
    root.add_command(category_app)
    root.add_command(cmd_export)
    root.add_command(backup_app)
