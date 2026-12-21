"""Integration tests for backup CLI commands and TUI Settings backup UI."""

from __future__ import annotations

import asyncio
import json
from datetime import date
from pathlib import Path

from click.testing import CliRunner

from ngkos_cli.cli.main import app
from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.tui.app import NgkosApp
from ngkos_cli.tui.screens.settings import SettingsScreen


def test_cli_backup_create_and_list_json(cli_runner: CliRunner, db_path: Path) -> None:
    add_res = cli_runner.invoke(
        app,
        ["--db", str(db_path), "out", "15rb", "makan", "-c", "Makan & Minum", "-d", "2026-12-20"],
    )
    assert add_res.exit_code == 0, add_res.output

    create_res = cli_runner.invoke(app, ["--db", str(db_path), "--json", "backup", "create"])
    assert create_res.exit_code == 0, create_res.output
    created_payload = json.loads(create_res.output)
    assert created_payload["ok"] is True
    assert created_payload["data"]["kind"] == "manual"
    assert Path(created_payload["data"]["path"]).is_file()

    list_res = cli_runner.invoke(app, ["--db", str(db_path), "--json", "backup", "list"])
    assert list_res.exit_code == 0, list_res.output
    list_payload = json.loads(list_res.output)
    assert list_payload["ok"] is True
    assert len(list_payload["data"]["backups"]) >= 1


def test_cli_backup_restore_with_force(cli_runner: CliRunner, db_path: Path) -> None:
    add_first = cli_runner.invoke(
        app,
        ["--db", str(db_path), "out", "12rb", "Awal", "-c", "Makan & Minum", "-d", "2026-12-20"],
    )
    assert add_first.exit_code == 0, add_first.output

    create_res = cli_runner.invoke(app, ["--db", str(db_path), "--json", "backup", "create"])
    assert create_res.exit_code == 0, create_res.output
    backup_filename = json.loads(create_res.output)["data"]["filename"]

    add_second = cli_runner.invoke(
        app,
        ["--db", str(db_path), "out", "25rb", "Baru", "-c", "Makan & Minum", "-d", "2026-12-20"],
    )
    assert add_second.exit_code == 0, add_second.output

    restore_res = cli_runner.invoke(
        app,
        ["--db", str(db_path), "--json", "backup", "restore", backup_filename, "--force"],
    )
    assert restore_res.exit_code == 0, restore_res.output
    assert json.loads(restore_res.output)["data"]["restored"] is True

    service = ServiceNgkos.new(db_path, auto_backup=False)
    try:
        txs = service.list_transactions()
        assert len(txs) == 1
        assert txs[0].note == "Awal"
    finally:
        service.close()


def test_cli_backup_restore_rejects_missing_file(cli_runner: CliRunner, db_path: Path) -> None:
    result = cli_runner.invoke(
        app,
        ["--db", str(db_path), "backup", "restore", "tidak_ada.db", "--force"],
    )
    assert result.exit_code != 0


def test_tui_settings_shows_backup_info_and_creates_manual_backup(db_path: Path) -> None:
    async def run_scenario() -> None:
        service = ServiceNgkos.new(db_path, auto_backup=False)
        try:
            service.record_transaction(
                "expense",
                10_000,
                "Sarapan",
                date(2026, 12, 20),
                category="Makan & Minum",
            )
            tui = NgkosApp(service)
            async with tui.run_test() as pilot:
                await tui.push_screen(SettingsScreen())
                await pilot.pause()

                await pilot.press("b")
                await pilot.pause()

                manual_backups = [
                    item
                    for item in service.backups.list_backups(include_migration=False)
                    if item.kind == "manual"
                ]
                assert len(manual_backups) == 1
        finally:
            service.close()

    asyncio.run(run_scenario())
