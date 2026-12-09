"""CLI integration tests using Click's CliRunner."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from click.testing import CliRunner

from ngkos_cli import config
from ngkos_cli.cli.main import app, main


def test_version_help_module_and_location(
    cli_runner: CliRunner, db_path: Path
) -> None:
    res = cli_runner.invoke(app, ["--version"])
    assert res.exit_code == 0
    assert config.APP_VERSION in res.stdout

    help_res = cli_runner.invoke(app, ["-h"])
    assert help_res.exit_code == 0
    assert config.CMD_OUT in help_res.stdout

    loc = cli_runner.invoke(app, ["--db", str(db_path), "lokasi"])
    assert loc.exit_code == 0
    assert "test.db" in loc.stdout
    assert main(["--version"]) == 0

    proc = subprocess.run(
        [sys.executable, "-m", "ngkos_cli", "--version"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert config.APP_VERSION in proc.stdout


def test_interactive_prompt_for_missing_note_and_date(
    cli_runner: CliRunner, db_path: Path
) -> None:
    res = cli_runner.invoke(
        app,
        ["--db", str(db_path), "out", "15000", "-c", "makan", "-a", "tunai"],
        input="Beli galon isi ulang + gorengan\nkemarin\n",
    )
    assert res.exit_code == 0, res.output
    assert "Catatan dan tanggal wajib diisi." in res.output
    assert "[OK] Tersimpan: Keluar Rp 15.000" in res.output
    assert "Makan & Minum" in res.output


def test_aliases_and_json_flag_positioning(
    cli_runner: CliRunner, db_path: Path
) -> None:
    # Alias 'masuk' + --json placed after arguments
    res_in = cli_runner.invoke(
        app,
        [
            "masuk",
            "1,5jt",
            "Kiriman",
            "-d",
            "2026-11-01",
            "-c",
            "kiriman",
            "--db",
            str(db_path),
            "--json",
        ],
    )
    assert res_in.exit_code == 0, res_in.output
    payload = json.loads(res_in.stdout)
    assert payload["ok"] is True
    assert payload["data"]["transaction"]["amount"] == 1_500_000

    # Alias 'keluar'
    res_out = cli_runner.invoke(
        app,
        [
            "--db",
            str(db_path),
            "keluar",
            "50rb",
            "Kopi",
            "-d",
            "2026-11-02",
            "-c",
            "jajan",
        ],
    )
    assert res_out.exit_code == 0, res_out.output

    # Transfer 'tf'
    res_tf = cli_runner.invoke(
        app,
        [
            "--db",
            str(db_path),
            "tf",
            "100rb",
            "Isi ewallet",
            "-d",
            "2026-11-03",
            "--from",
            "tunai",
            "--to",
            "e-wallet",
        ],
    )
    assert res_tf.exit_code == 0, res_tf.output

    # Check saldo --json
    res_bal = cli_runner.invoke(app, ["saldo", "--db", str(db_path), "--json"])
    assert res_bal.exit_code == 0, res_bal.output
    bal_data = json.loads(res_bal.stdout)["data"]
    assert bal_data["total_balance"] == 1_450_000


def test_full_cli_lifecycle_crud_budget_bills_master_export(
    cli_runner: CliRunner, db_path: Path, tmp_path: Path
) -> None:
    db_args = ["--db", str(db_path)]

    # Master data: account & category
    assert (
        cli_runner.invoke(
            app,
            [*db_args, "akun", "add", "BCA", "--type", "bank", "--saldo-awal", "500rb"],
        ).exit_code
        == 0
    )
    assert (
        cli_runner.invoke(
            app, [*db_args, "kategori", "add", "Ngopi", "--type", "expense"]
        ).exit_code
        == 0
    )

    # Transaction + edit + log + rm
    res_tx = cli_runner.invoke(
        app,
        [
            *db_args,
            "--json",
            "out",
            "30rb",
            "Latte",
            "-d",
            "2026-11-05",
            "-c",
            "Ngopi",
            "-a",
            "BCA",
        ],
    )
    assert res_tx.exit_code == 0, res_tx.output
    tx_id = json.loads(res_tx.stdout)["data"]["transaction"]["id"]

    res_edit = cli_runner.invoke(
        app,
        [*db_args, "edit", str(tx_id), "--amount", "35rb", "--note", "Caramel Latte"],
    )
    assert res_edit.exit_code == 0, res_edit.output

    res_log = cli_runner.invoke(
        app, [*db_args, "--json", "log", "--cari", "Caramel", "-a", "BCA"]
    )
    assert res_log.exit_code == 0, res_log.output
    log_items = json.loads(res_log.stdout)["data"]
    assert len(log_items) == 1
    assert log_items[0]["amount"] == 35000

    # Budgets
    assert (
        cli_runner.invoke(
            app, [*db_args, "budget", "set", "Ngopi", "100rb", "--month", "2026-11"]
        ).exit_code
        == 0
    )
    res_bstat = cli_runner.invoke(
        app, [*db_args, "--json", "budget", "status", "--month", "2026-11"]
    )
    assert res_bstat.exit_code == 0, res_bstat.output
    assert json.loads(res_bstat.stdout)["data"][0]["spent_amount"] == 35000

    # Recurring bills (including 'pay' alias -> 'bayar')
    assert (
        cli_runner.invoke(
            app,
            [
                *db_args,
                "tagihan",
                "add",
                "WiFi Kos",
                "150rb",
                "-c",
                "Internet",
                "--due",
                "10",
                "-a",
                "BCA",
            ],
        ).exit_code
        == 0
    )
    assert (
        cli_runner.invoke(
            app,
            [*db_args, "tagihan", "pay", "WiFi", "Bayar WiFi Nov", "-d", "2026-11-10"],
        ).exit_code
        == 0
    )
    res_bills = cli_runner.invoke(
        app, [*db_args, "--json", "tagihan", "list", "--month", "2026-11"]
    )
    assert res_bills.exit_code == 0, res_bills.output
    assert json.loads(res_bills.stdout)["data"][0]["is_paid"] is True

    # Summary & Export
    res_rekap = cli_runner.invoke(
        app, [*db_args, "--json", "rekap", "--month", "2026-11"]
    )
    assert res_rekap.exit_code == 0, res_rekap.output
    assert json.loads(res_rekap.stdout)["data"]["total_expense"] == 185000

    xlsx_out = tmp_path / "report.xlsx"
    res_exp = cli_runner.invoke(
        app, [*db_args, "export", "-o", str(xlsx_out), "-f", "xlsx"]
    )
    assert res_exp.exit_code == 0, res_exp.output
    assert xlsx_out.is_file()

    # Remove transaction & budget
    assert cli_runner.invoke(app, [*db_args, "rm", str(tx_id), "--force"]).exit_code == 0
    assert (
        cli_runner.invoke(
            app, [*db_args, "budget", "rm", "Ngopi", "--month", "2026-11"]
        ).exit_code
        == 0
    )


def test_cli_plans_groups_links_and_buy_alias(
    cli_runner: CliRunner, db_path: Path
) -> None:
    db_args = ["--db", str(db_path)]

    # Create plan group using 'rencana' alias
    res_grp = cli_runner.invoke(
        app,
        [*db_args, "--json", "rencana", "group", "add", "Upgrade Laptop", "--month", "2026-12"],
    )
    assert res_grp.exit_code == 0, res_grp.output
    assert json.loads(res_grp.stdout)["data"]["name"] == "Upgrade Laptop"

    # Add plan with min-max budget & initial link
    res_add = cli_runner.invoke(
        app,
        [
            *db_args,
            "--json",
            "plan",
            "add",
            "SSD NVMe 1TB",
            "--group",
            "Upgrade",
            "--min",
            "900rb",
            "--max",
            "1,2jt",
            "--priority",
            "high",
            "-c",
            "Kebutuhan",
            "--url",
            "https://tokopedia.com/ssd",
            "--link-title",
            "Tokopedia",
        ],
    )
    assert res_add.exit_code == 0, res_add.output
    plan_data = json.loads(res_add.stdout)["data"]
    plan_id = plan_data["id"]
    assert plan_data["link_count"] == 1

    # Add second link and promote it to primary
    res_link = cli_runner.invoke(
        app,
        [
            *db_args,
            "--json",
            "plan",
            "link",
            "add",
            str(plan_id),
            "https://shopee.co.id/ssd",
            "--title",
            "Shopee",
            "--price",
            "950rb",
            "--primary",
        ],
    )
    assert res_link.exit_code == 0, res_link.output

    # Show plan detail + links
    res_show = cli_runner.invoke(
        app, [*db_args, "--json", "plan", "show", str(plan_id)]
    )
    assert res_show.exit_code == 0, res_show.output
    show_data = json.loads(res_show.stdout)["data"]
    assert len(show_data["links"]) == 2
    assert show_data["primary_link"] == "https://shopee.co.id/ssd"

    # Buy plan & record expense transaction automatically
    res_buy = cli_runner.invoke(
        app,
        [
            *db_args,
            "--json",
            "plan",
            "buy",
            str(plan_id),
            "--price",
            "940rb",
            "-d",
            "2026-11-28",
            "--catat",
        ],
    )
    assert res_buy.exit_code == 0, res_buy.output
    bought = json.loads(res_buy.stdout)["data"]
    assert bought["status"] == "bought"
    assert bought["actual_price"] == 940_000
    assert bought["transaction_id"] is not None


def test_cli_reset_data_confirmation_and_force(
    cli_runner: CliRunner, db_path: Path
) -> None:
    db_args = ["--db", str(db_path)]
    assert (
        cli_runner.invoke(
            app, [*db_args, "in", "250rb", "Bonus", "-d", "2026-11-15", "-c", "gaji"]
        ).exit_code
        == 0
    )

    # Cancel interactive confirmation
    res_cancel = cli_runner.invoke(app, [*db_args, "reset"], input="n\n")
    assert res_cancel.exit_code == 0, res_cancel.output
    assert "Dibatalkan." in res_cancel.output

    # Verify balance still intact
    res_bal_before = cli_runner.invoke(app, [*db_args, "--json", "saldo"])
    assert json.loads(res_bal_before.stdout)["data"]["total_balance"] == 250_000

    # JSON mode requires --force
    res_no_force = cli_runner.invoke(app, [*db_args, "--json", "reset"])
    assert res_no_force.exit_code != 0

    # Force reset clears everything
    res_reset = cli_runner.invoke(app, [*db_args, "--json", "reset", "--force"])
    assert res_reset.exit_code == 0, res_reset.output
    assert json.loads(res_reset.stdout)["data"]["reset"] is True

    res_bal_after = cli_runner.invoke(app, [*db_args, "--json", "saldo"])
    assert json.loads(res_bal_after.stdout)["data"]["total_balance"] == 0
    res_acc_after = cli_runner.invoke(app, [*db_args, "--json", "akun", "list", "--all"])
    assert json.loads(res_acc_after.stdout)["data"] == []
    res_cat_after = cli_runner.invoke(app, [*db_args, "--json", "kategori", "list", "--all"])
    assert json.loads(res_cat_after.stdout)["data"] == []
