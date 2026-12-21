"""Unit tests for ServiceNgkos workflows and CSV/JSON/XLSX export."""

from __future__ import annotations

import csv
import json
import zipfile
from pathlib import Path

import pytest

from ngkos_cli.exceptions import InvalidInputError, ParentAmountExceededError
from ngkos_cli.services.export import EXPORT_HEADERS, export_transactions
from ngkos_cli.services.transactions import ServiceNgkos


def test_transactions_transfers_and_balances(service: ServiceNgkos) -> None:
    service.record_transaction(
        "income", "1,5jt", "Kiriman bulanan", "2026-11-01", category="kiriman"
    )
    service.record_transaction("expense", "25rb", "Nasi padang", "kemarin", category="makan")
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
        service.record_transaction("expense", "10rb", "   ", "2026-11-26", category="makan")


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

    bill = service.add_recurring_bill("Sewa Kos", "850rb", "Bayar Kos", 5, "Rekening Utama")
    unpaid = service.list_recurring_bills("2026-11")
    assert len(unpaid) == 1
    assert not unpaid[0].is_paid

    service.pay_recurring_bill(bill.id, "Bayar kos Nov", "2026-11-05")
    paid = service.list_recurring_bills("2026-11")
    assert paid[0].is_paid
    assert paid[0].paid_amount == 850_000


def test_export_csv_json_and_xlsx(service: ServiceNgkos, tmp_path: Path) -> None:
    service.record_transaction("expense", "15rb", "Beli galon", "2026-11-24", category="makan")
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
        service.add_plan("Invalid Budget", min_budget="500rb", max_budget="200rb")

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
    service.record_transaction("income", "1jt", "Bonus", "2026-11-10", category="Gaji / Freelance")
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


def test_parent_child_balances_budget_summary_and_full_allocation(
    service: ServiceNgkos,
) -> None:
    service.set_budget("Makan & Minum", "200rb", "2026-11")
    service.set_budget("Kebutuhan Harian", "100rb", "2026-11")

    parent = service.record_transaction(
        "expense",
        "100rb",
        "Superindo",
        "2026-11-10",
        account="E-Wallet",
        category="Kebutuhan Harian",
    )
    child_rice = service.record_transaction(
        "expense",
        "72rb",
        "Beras 5kg",
        parent_transaction_id=parent.id,
        category="Makan & Minum",
    )
    service.record_transaction(
        "expense",
        "15rb",
        "Sabun mandi",
        parent_transaction_id=parent.id,
        category="Kebutuhan Harian",
    )

    assert child_rice.parent_transaction_id == parent.id
    assert child_rice.account_name == "E-Wallet"
    assert child_rice.transaction_date == parent.transaction_date

    # Zero double-counting in balances
    balances = {b.name: b.current_balance for b in service.get_account_balances()}
    assert balances["E-Wallet"] == -100_000
    assert service.get_total_balance() == -100_000

    # Monthly summary & budgets reflect children + parent remainder (13rb in Kebutuhan Harian)
    summary = service.get_monthly_summary("2026-11")
    assert summary.total_expense == 100_000
    assert summary.expense_by_category == (
        ("Makan & Minum", 72_000),
        ("Kebutuhan Harian", 28_000),
    )
    budgets = {b.category_name: b.spent_amount for b in summary.budget_statuses}
    assert budgets["Makan & Minum"] == 72_000
    assert budgets["Kebutuhan Harian"] == 28_000

    # Default list returns parent-only with metadata
    listed = service.list_transactions()
    assert len(listed) == 1
    assert listed[0].id == parent.id
    assert listed[0].detail_count == 2
    assert listed[0].allocated_amount == 87_000
    assert listed[0].unallocated_amount == 13_000

    # Search inside child returns parent with matched_child_note
    search_hits = service.list_transactions(search="beras")
    assert len(search_hits) == 1
    assert search_hits[0].id == parent.id
    assert search_hits[0].matched_child_note == "Beras 5kg"

    # Search matching parent directly leaves matched_child_note unset
    parent_hits = service.list_transactions(search="superindo")
    assert len(parent_hits) == 1
    assert parent_hits[0].matched_child_note is None

    # Full allocation moves remaining 13rb to Transportasi
    service.record_transaction(
        "expense",
        "13rb",
        "Parkir & ongkos",
        parent_transaction_id=parent.id,
        category="Transportasi",
    )
    summary_full = service.get_monthly_summary("2026-11")
    assert summary_full.total_expense == 100_000
    assert summary_full.expense_by_category == (
        ("Makan & Minum", 72_000),
        ("Kebutuhan Harian", 15_000),
        ("Transportasi", 13_000),
    )

    # Next month opening balance does not double-count children
    next_summary = service.get_monthly_summary("2026-12")
    assert next_summary.opening_balance == -100_000


def test_parent_child_over_allocation_sync_and_validation(
    service: ServiceNgkos,
    tmp_path: Path,
) -> None:
    income = service.record_transaction(
        "income", "500rb", "Kiriman", "2026-11-01", category="Kiriman Orang Tua"
    )
    parent = service.record_transaction(
        "expense",
        "100rb",
        "Supermarket",
        "2026-11-10",
        account="Tunai",
        category="Kebutuhan Harian",
    )
    child = service.record_transaction(
        "expense",
        "80rb",
        "Sembako",
        parent_transaction_id=parent.id,
        category="Makan & Minum",
    )

    # Cannot add child to income or to another child
    with pytest.raises(InvalidInputError):
        service.record_transaction(
            "expense", "10rb", "Invalid", parent_transaction_id=income.id, category="Makan"
        )
    with pytest.raises(InvalidInputError):
        service.record_transaction(
            "expense", "10rb", "Depth 2", parent_transaction_id=child.id, category="Makan"
        )

    # Over-allocate on create raises ParentAmountExceededError without mutating DB
    with pytest.raises(ParentAmountExceededError) as exc_info:
        service.record_transaction(
            "expense",
            "30rb",
            "Detergen",
            parent_transaction_id=parent.id,
            category="Kebutuhan Harian",
        )
    assert exc_info.value.parent_id == parent.id
    assert exc_info.value.parent_amount == 100_000
    assert exc_info.value.new_allocated_amount == 110_000
    assert exc_info.value.excess_amount == 10_000
    assert service.get_transaction(parent.id).amount == 100_000

    # Retrying with raise_parent=True atomically raises parent
    child2 = service.record_transaction(
        "expense",
        "30rb",
        "Detergen",
        parent_transaction_id=parent.id,
        category="Kebutuhan Harian",
        raise_parent=True,
    )
    assert service.get_transaction(parent.id).amount == 110_000
    assert service.get_transaction(parent.id).unallocated_amount == 0

    # Over-allocate on edit raises ParentAmountExceededError
    with pytest.raises(ParentAmountExceededError):
        service.update_transaction(child2.id, amount="45rb")
    assert service.get_transaction(parent.id).amount == 110_000

    # Confirm raise on edit
    service.update_transaction(child2.id, amount="45rb", raise_parent=True)
    assert service.get_transaction(parent.id).amount == 125_000

    # Lowering parent below allocated sum is rejected
    with pytest.raises(InvalidInputError):
        service.update_transaction(parent.id, amount="120rb")

    # Editing child account/date directly is rejected
    with pytest.raises(InvalidInputError):
        service.update_transaction(child.id, account="E-Wallet")
    with pytest.raises(InvalidInputError):
        service.update_transaction(child.id, transaction_date="2026-11-12")

    # Editing parent account & date syncs all children automatically
    service.update_transaction(parent.id, account="E-Wallet", transaction_date="2026-11-12")
    children = service.list_transaction_children(parent.id)
    assert len(children) == 2
    assert all(c.account_name == "E-Wallet" for c in children)
    assert all(c.transaction_date.isoformat() == "2026-11-12" for c in children)
    balances = {b.name: b.current_balance for b in service.get_account_balances()}
    assert balances["Tunai"] == 500_000
    assert balances["E-Wallet"] == -125_000

    # Export flat CSV/JSON/XLSX keeps parent_transaction_id at the last column
    all_items = service.list_transactions(include_children=True)
    assert EXPORT_HEADERS[-1] == "parent_transaction_id"
    csv_path = tmp_path / "pc.csv"
    json_path = tmp_path / "pc.json"
    xlsx_path = tmp_path / "pc.xlsx"
    export_transactions(all_items, output_path=csv_path)
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == list(EXPORT_HEADERS)
    parent_row = next(r for r in rows[1:] if int(r[0]) == parent.id)
    child_row = next(r for r in rows[1:] if int(r[0]) == child.id)
    assert parent_row[10] == ""
    assert child_row[10] == str(parent.id)

    export_transactions(all_items, output_path=json_path)
    parsed = json.loads(json_path.read_text(encoding="utf-8"))
    parent_json = next(item for item in parsed if item["id"] == parent.id)
    assert parent_json["parent_transaction_id"] is None
    assert parent_json["detail_count"] == 2
    assert parent_json["allocated_amount"] == 125_000
    assert parent_json["unallocated_amount"] == 0

    export_transactions(all_items, output_path=xlsx_path)
    with zipfile.ZipFile(xlsx_path, "r") as zf:
        sheet_xml = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
        assert "parent_transaction_id" in sheet_xml
        assert f"<v>{parent.id}</v>" in sheet_xml


def test_parent_child_inactive_account_balance_and_transfer_search(
    service: ServiceNgkos,
) -> None:
    # Transfer search matches destination account name (to_account_name)
    transfer = service.record_transaction(
        "transfer",
        "50rb",
        "Top up saldo",
        "2026-11-05",
        account="Tunai",
        to_account="E-Wallet",
    )
    hits = service.list_transactions(search="E-Wallet")
    assert any(tx.id == transfer.id for tx in hits)

    # Parent + child on an account that is later archived
    parent = service.record_transaction(
        "expense",
        "100rb",
        "Superindo",
        "2026-11-10",
        account="E-Wallet",
        category="Kebutuhan Harian",
    )
    child = service.record_transaction(
        "expense",
        "72rb",
        "Beras 5kg",
        parent_transaction_id=parent.id,
        category="Makan & Minum",
    )

    # Both active-only and include-inactive balances must NOT double-count child
    active_bal = {b.name: b.current_balance for b in service.get_account_balances()}
    all_bal = {
        b.name: b.current_balance for b in service.get_account_balances(include_inactive=True)
    }
    assert active_bal["E-Wallet"] == -50_000
    assert all_bal["E-Wallet"] == -50_000

    ewallet = service.resolve_account("E-Wallet", active_only=True)
    service.toggle_account(ewallet.id)
    archived_bal = {
        b.name: b.current_balance for b in service.get_account_balances(include_inactive=True)
    }
    assert archived_bal["E-Wallet"] == -50_000

    # Adding/updating a child with matching archived account passes lock check; mismatch rejects
    child2 = service.record_transaction(
        "expense",
        "10rb",
        "Garam",
        parent_transaction_id=parent.id,
        account="E-Wallet",
        category="Kebutuhan Harian",
    )
    assert child2.account_id == ewallet.id
    with pytest.raises(InvalidInputError, match="mengikuti transaksi induk"):
        service.record_transaction(
            "expense",
            "5rb",
            "Salah akun",
            parent_transaction_id=parent.id,
            account="Tunai",
            category="Kebutuhan Harian",
        )
    updated_child = service.update_transaction(child.id, note="Beras putih", account="E-Wallet")
    assert updated_child.note == "Beras putih"
    with pytest.raises(InvalidInputError, match="terkunci mengikuti transaksi induk"):
        service.update_transaction(child.id, account="Tunai")

    # Whitespace-only search does not trigger matched_child_note
    ws_hits = service.list_transactions(search="   ")
    assert all(tx.matched_child_note is None for tx in ws_hits)
