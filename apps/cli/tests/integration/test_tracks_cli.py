"""Integration tests for `ngkos track` CLI commands using isolated temp DB."""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from ngkos_cli.cli.main import app


def test_track_cli_lifecycle_preserves_transactions(cli_runner: CliRunner, db_path: Path) -> None:
    base = ["--db", str(db_path)]

    res_tx = cli_runner.invoke(
        app, [*base, "out", "25rb", "Nasi goreng", "-c", "Makan & Minum", "-d", "2026-11-20"]
    )
    assert res_tx.exit_code == 0, res_tx.output

    res_add = cli_runner.invoke(
        app,
        [
            *base,
            "track",
            "add",
            "Konsumsi Harian",
            "-c",
            "Makan & Minum",
            "-c",
            "Jajan & Nongkrong",
            "--desc",
            "Pantau makan",
        ],
    )
    assert res_add.exit_code == 0, res_add.output
    assert "Konsumsi Harian" in res_add.output

    res_list = cli_runner.invoke(
        app, [*base, "track", "list", "--period", "month", "--month", "2026-11"]
    )
    assert res_list.exit_code == 0, res_list.output
    assert "Konsumsi Harian" in res_list.output
    assert "25.000" in res_list.output

    res_show = cli_runner.invoke(
        app, [*base, "track", "show", "Konsumsi", "--period", "month", "--month", "2026-11"]
    )
    assert res_show.exit_code == 0, res_show.output
    assert "Nasi goreng" in res_show.output

    res_edit = cli_runner.invoke(
        app, [*base, "track", "edit", "Konsumsi", "--name", "Makan & Kopi", "--order", "2"]
    )
    assert res_edit.exit_code == 0, res_edit.output
    assert "Makan & Kopi" in res_edit.output

    res_rm = cli_runner.invoke(app, [*base, "track", "rm", "Makan & Kopi", "--yes"])
    assert res_rm.exit_code == 0, res_rm.output

    # Transactions remain intact after track removal
    res_log = cli_runner.invoke(app, [*base, "log"])
    assert res_log.exit_code == 0, res_log.output
    assert "Nasi goreng" in res_log.output
