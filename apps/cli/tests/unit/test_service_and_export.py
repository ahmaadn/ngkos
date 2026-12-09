"""Unit tests for ServiceNgkos workflows and CSV/JSON/XLSX export."""

from __future__ import annotations

import csv
import json
import zipfile
from pathlib import Path

import pytest

from ngkos_cli.exceptions import InvalidInputError
from ngkos_cli.services.export import export_transactions
from ngkos_cli.services.transactions import ServiceNgkos


def test_transactions_transfers_and_balances(service: ServiceNgkos) -> None:
    service.record_transaction(
        "income", "1,5jt", "Kiriman bulanan", "2026-11-01", category="kiriman"
    )
    service.record_transaction(
        "expense", "25rb", "Nasi padang", "kemarin", category="makan"
    )
    service.record_transaction(
        "transfer",
        "200rb",
        "Topup ewallet",
        "2026-11-26",
        account="tunai",
        to_account="e-wallet",
    )

    balances = {b.name: b.current_balance for b in service.get_account_balances()}
    assert balances["Tunai"] == 1_500_000 - 25_000 - 200_000
    assert balances["E-Wallet"] == 200_000
    assert service.get_total_balance() == 1_475_000

    summary = service.get_monthly_summary("2026-11")
    assert summary.total_income == 1_500_000
    assert summary.total_expense == 25_000
    assert summary.net_cashflow == 1_475_000
    assert summary.closing_balance == 1_475_000
    assert summary.expense_by_category == (("Makan & Minum", 25_000),)

    with pytest.raises(InvalidInputError):
        service.record_transaction(
            "transfer",
            "10rb",
            "Invalid",
            "2026-11-26",
            account="tunai",
            to_account="tunai",
        )
    with pytest.raises(InvalidInputError):
        service.record_transaction(
            "expense", "10rb", "   ", "2026-11-26", category="makan"
        )


def test_budgets_and_recurring_bills(service: ServiceNgkos) -> None:
    budget = service.set_budget("makan", "100rb", "2026-11")
    assert budget.limit_amount == 100_000

    tx = service.record_transaction(
        "expense", "90rb", "Makan siang", "2026-11-26", category="makan"
    )
    alert = service.get_budget_alert(tx.category_id, tx.transaction_date)
    assert alert is not None
    assert alert.usage_percent == 90.0
    assert alert.remaining_amount == 10_000

    bill = service.add_recurring_bill(
        "Sewa Kos", "850rb", "Bayar Kos", 5, "Rekening Utama"
    )
    unpaid = service.list_recurring_bills("2026-11")
    assert len(unpaid) == 1
    assert not unpaid[0].is_paid

    service.pay_recurring_bill(bill.id, "Bayar kos Nov", "2026-11-05")
    paid = service.list_recurring_bills("2026-11")
    assert paid[0].is_paid
    assert paid[0].paid_amount == 850_000


def test_export_csv_json_and_xlsx(service: ServiceNgkos, tmp_path: Path) -> None:
    service.record_transaction(
        "expense", "15rb", "Beli galon", "2026-11-24", category="makan"
    )
    items = service.list_transactions()

    csv_path = tmp_path / "out.csv"
    json_path = tmp_path / "out.json"
    xlsx_path = tmp_path / "out.xlsx"

    export_transactions(items, output_path=csv_path)
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    assert len(rows) == 2
    assert rows[1][8] == "Beli galon"

    # Existing file blocked without force=True
    with pytest.raises(InvalidInputError):
        export_transactions(items, output_path=csv_path, force=False)
    export_transactions(items, output_path=csv_path, force=True)

    export_transactions(items, output_path=json_path)
    parsed_json = json.loads(json_path.read_text(encoding="utf-8"))
    assert len(parsed_json) == 1
    assert parsed_json[0]["amount"] == 15000

    export_transactions(items, output_path=xlsx_path)
    with zipfile.ZipFile(xlsx_path, "r") as zf:
        names = set(zf.namelist())
        assert "[Content_Types].xml" in names
        assert "xl/worksheets/sheet1.xml" in names
        sheet_xml = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
        assert "Beli galon" in sheet_xml
        assert "<v>15000</v>" in sheet_xml


def test_plans_groups_links_and_purchase_lifecycle(service: ServiceNgkos) -> None:
    group = service.add_plan_group(
        "Setup Kos", description="Perlengkapan meja belajar", target_month="2026-12"
    )
    plan = service.add_plan(
        "Kursi Ergonomis",
        group=group.name,
        min_budget="500rb",
        max_budget="800rb",
        priority="high",
        category="Kebutuhan Harian",
        account="Tunai",
        target_date="2026-12-10",
        initial_url="https://tokopedia.com/kursi",
        link_title="Tokopedia",
        listed_price="750rb",
    )
    assert plan.group_name == "Setup Kos"
    assert plan.min_budget == 500_000
    assert plan.max_budget == 800_000
    assert plan.link_count == 1

    with pytest.raises(InvalidInputError):
        service.add_plan(
            "Invalid Budget", min_budget="500rb", max_budget="200rb"
        )

    second_link = service.add_plan_link(
        plan.id, "https://shopee.co.id/kursi", title="Shopee", listed_price="690rb"
    )
    service.set_primary_plan_link(second_link.id)
    refreshed_links = service.list_plan_links(plan.id)
    assert refreshed_links[0].is_primary
    assert refreshed_links[0].id == second_link.id

    bought = service.mark_plan_bought(
        plan.id,
        actual_price="680rb",
        purchased_at="2026-11-26",
        record_expense=True,
    )
    assert bought.status == "bought"
    assert bought.actual_price == 680_000
    assert bought.budget_variance == -120_000
    assert bought.transaction_id is not None
    assert service.get_total_balance() == -680_000

    plan_skip = service.add_plan(
        "Lampu RGB", group=group.id, min_budget="100rb", max_budget="200rb"
    )
    skipped = service.mark_plan_skipped(plan_skip.id, note="Tidak butuh dulu")
    assert skipped.status == "skipped"
    assert skipped.actual_price is None

    reopened = service.reopen_plan(skipped.id)
    assert reopened.status == "planned"

    summaries = {s.group_name: s for s in service.list_plan_group_summaries()}
    setup_summary = summaries["Setup Kos"]
    assert setup_summary.bought_count == 1
    assert setup_summary.planned_count == 1
    assert setup_summary.actual_spent_total == 680_000
    assert setup_summary.planned_min_total == 100_000
    assert setup_summary.planned_max_total == 200_000


def test_reset_all_data_clears_all_tables_without_reseeding(service: ServiceNgkos) -> None:
    service.add_account("BCA", "bank", "500rb")
    service.add_category("Ngopi", "expense")
    service.record_transaction(
        "income", "1jt", "Bonus", "2026-11-10", category="Gaji / Freelance"
    )
    service.set_budget("Ngopi", "150rb", "2026-11")
    service.add_recurring_bill("WiFi", "100rb", "Internet", 10, "BCA")
    grp = service.add_plan_group("Setup")
    service.add_plan(
        "Monitor",
        group=grp.id,
        min_budget="1jt",
        initial_url="https://example.com/monitor",
    )

    service.reset_all_data()

    assert service.list_transactions() == []
    assert service.list_budget_statuses("2026-11") == []
    assert service.list_recurring_bills("2026-11", include_inactive=True) == []
    assert service.list_plans(include_archived_groups=True) == []
    assert service.list_accounts(include_inactive=True) == []
    assert service.list_plan_groups(include_archived=True) == []
    assert service.list_categories(include_inactive=True) == []
    assert service.get_total_balance() == 0
