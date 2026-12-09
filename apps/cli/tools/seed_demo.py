"""Populate a realistic ngkos SQLite database for manual CLI and TUI testing."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from ngkos_cli.config import TransactionType
from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.storage.sqlite.repository import SqliteRepository
from ngkos_cli.utils.dates import format_month_key, shift_month, start_of_month

DEFAULT_DEMO_DB = Path(".tmp/demo.db")


@dataclass(frozen=True, slots=True)
class SeedSummary:
    """Counts of seeded records created for manual testing."""

    accounts: int
    transactions: int
    budgets: int
    bills: int
    plan_groups: int
    plans: int


def seed_demo_data(service: ServiceNgkos, *, reference_date: date | None = None) -> SeedSummary:
    """Populate `service` with realistic boarding-house finance data.

    Assumes a freshly initialized database (with default seed accounts and categories).

    Args:
        service: Application service bound to the target repository.
        reference_date: Anchor date for relative transactions (defaults to `service.today()`).

    Returns:
        Counts of created demo entities.
    """
    today = reference_date or service.today()
    this_month = start_of_month(today)
    prev_month = shift_month(this_month, -1)

    extra_accounts = (
        ("BCA", "bank", 2_500_000),
        ("GoPay", "ewallet", 350_000),
        ("SeaBank", "bank", 1_200_000),
    )
    for name, acc_type, initial_balance in extra_accounts:
        service.add_account(name, acc_type, initial_balance)

    # Previous month income, transfers, and expenses so month-over-month navigation has data.
    prev_entries: list[tuple[TransactionType, int, str, str | None, str | None, int, str]] = [
        ("income", 2_500_000, "BCA", "Kiriman Orang Tua", None, 1, "Kiriman bulanan"),
        ("income", 850_000, "SeaBank", "Gaji / Freelance", None, 14, "Proyek landing page"),
        ("transfer", 400_000, "BCA", None, "GoPay", 2, "Top up GoPay"),
        ("transfer", 300_000, "BCA", None, "Tunai", 3, "Tarik tunai ATM"),
        ("expense", 850_000, "BCA", "Bayar Kos", None, 1, "Sewa kos bulan lalu"),
        ("expense", 150_000, "GoPay", "Internet & Pulsa", None, 5, "Paket WiFi kos"),
        ("expense", 42_000, "Tunai", "Makan & Minum", None, 6, "Warteg + es teh"),
        ("expense", 65_000, "GoPay", "Jajan & Nongkrong", None, 9, "Kopi & roti"),
        ("expense", 35_000, "Tunai", "Laundry", None, 12, "Laundry kiloan 5kg"),
        ("expense", 120_000, "BCA", "Kebutuhan Harian", None, 18, "Sabun, detergen, tisu"),
        ("expense", 55_000, "GoPay", "Transportasi", None, 22, "Ojek & bensin"),
    ]
    tx_count = 0
    for tx_type, amount, account, category, to_account, day, note in prev_entries:
        tx_date = prev_month.replace(day=day)
        service.record_transaction(
            tx_type,
            amount,
            note,
            tx_date,
            account=account,
            to_account=to_account,
            category=category,
        )
        tx_count += 1

    # Current month income & transfers.
    service.record_transaction(
        "income",
        2_500_000,
        "Kiriman bulanan",
        this_month,
        account="BCA",
        category="Kiriman Orang Tua",
    )
    service.record_transaction(
        "income", 600_000, "Desain poster", today, account="SeaBank", category="Gaji / Freelance"
    )
    service.record_transaction(
        "transfer", 500_000, "Top up e-wallet", this_month, account="BCA", to_account="GoPay"
    )
    service.record_transaction(
        "transfer", 250_000, "Uang pegangan", this_month, account="BCA", to_account="Tunai"
    )
    tx_count += 4

    # Spread daily expenses across elapsed days so Sparkline shows realistic peaks and valleys.
    daily_expenses: list[tuple[int, int, str, str, str]] = [
        (0, 38_000, "Tunai", "Makan & Minum", "Ayam geprek + es jeruk"),
        (1, 24_000, "GoPay", "Makan & Minum", "Nasi padang"),
        (2, 75_000, "GoPay", "Jajan & Nongkrong", "Nongkrong kopi malam"),
        (3, 18_000, "Tunai", "Transportasi", "Parkir & bensin"),
        (4, 145_000, "BCA", "Kebutuhan Harian", "Belanja bulanan minimarket"),
        (5, 32_000, "Tunai", "Makan & Minum", "Soto ayam"),
        (6, 95_000, "GoPay", "Jajan & Nongkrong", "Makan bareng teman kos"),
        (7, 28_000, "Tunai", "Laundry", "Laundry setrika 4kg"),
        (8, 210_000, "BCA", "Kebutuhan Harian", "Perlengkapan kamar"),
        (9, 45_000, "GoPay", "Makan & Minum", "Mie ayam + bakso"),
        (10, 60_000, "GoPay", "Transportasi", "Ojek online"),
        (11, 22_000, "Tunai", "Makan & Minum", "Pecel lele"),
    ]
    for days_ago, amount, account, category, note in daily_expenses:
        tx_date = today - timedelta(days=days_ago)
        if start_of_month(tx_date) == this_month:
            service.record_transaction(
                "expense", amount, note, tx_date, account=account, category=category
            )
            tx_count += 1

    # Monthly budgets (including one near/over limit to showcase warning/error states).
    month_key = format_month_key(this_month)
    budgets = (
        ("Makan & Minum", 1_000_000),
        ("Jajan & Nongkrong", 180_000),
        ("Kebutuhan Harian", 400_000),
        ("Transportasi", 250_000),
    )
    for category_name, limit_amount in budgets:
        service.set_budget(category_name, limit_amount, month_key)

    # Recurring bills (1 paid this month, 2 unpaid).
    rent_bill = service.add_recurring_bill(
        "Sewa Kos", 850_000, "Bayar Kos", due_day=1, default_account="BCA"
    )
    service.pay_recurring_bill(
        rent_bill.id,
        note="Sewa kos bulan ini",
        transaction_date=this_month,
        account="BCA",
    )
    tx_count += 1
    service.add_recurring_bill(
        "Internet / WiFi", 150_000, "Internet & Pulsa", due_day=10, default_account="GoPay"
    )
    service.add_recurring_bill(
        "Token Listrik", 100_000, "Listrik & Air", due_day=15, default_account="GoPay"
    )

    # Grouped purchase plans with links.
    setup_group = service.add_plan_group(
        "Setup Kos",
        description="Perlengkapan belajar dan kenyamanan kamar",
        target_month=month_key,
        sort_order=1,
    )
    gadget_group = service.add_plan_group(
        "Wishlist Gadget",
        description="Aksesori kerja & kuliah",
        sort_order=2,
    )

    desk = service.add_plan(
        "Meja Belajar Lipat",
        group=setup_group.id,
        min_budget=180_000,
        max_budget=260_000,
        priority="high",
        category="Kebutuhan Harian",
        account="BCA",
        target_date=today + timedelta(days=10),
        note="Cari yang kokoh minimal 80cm",
        initial_url="https://tokopedia.example/meja-lipat-80cm",
        link_title="Tokopedia Official",
        listed_price=225_000,
    )
    service.add_plan_link(
        desk.id,
        "https://shopee.example/meja-kayu-lipat",
        title="Shopee Mall",
        listed_price=240_000,
    )

    lamp = service.add_plan(
        "Lampu Belajar LED",
        group=setup_group.id,
        min_budget=75_000,
        max_budget=120_000,
        priority="medium",
        category="Kebutuhan Harian",
        account="GoPay",
        initial_url="https://tokopedia.example/lampu-led-clip",
        link_title="Tokopedia",
        listed_price=89_000,
    )
    service.mark_plan_bought(
        lamp.id,
        actual_price=89_000,
        purchased_at=this_month,
        record_expense=True,
        account="GoPay",
        category="Kebutuhan Harian",
        note="Beli lampu belajar LED",
    )
    tx_count += 1

    service.add_plan(
        "Rak Sepatu 4 Susun",
        group=setup_group.id,
        min_budget=60_000,
        max_budget=95_000,
        priority="low",
        category="Kebutuhan Harian",
        account="Tunai",
    )
    service.add_plan(
        "TWS Earbuds",
        group=gadget_group.id,
        min_budget=250_000,
        max_budget=350_000,
        priority="medium",
        category="Kebutuhan Harian",
        account="SeaBank",
        initial_url="https://tokopedia.example/tws-anc",
        link_title="Official Store",
        listed_price=299_000,
    )

    return SeedSummary(
        accounts=len(extra_accounts),
        transactions=tx_count,
        budgets=len(budgets),
        bills=3,
        plan_groups=2,
        plans=4,
    )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create a realistic demo SQLite database.")
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DEMO_DB,
        help=f"Target SQLite file path (default: {DEFAULT_DEMO_DB}).",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing target DB file before seeding.",
    )
    return parser.parse_args()


def main() -> int:
    """CLI entry point for `tools/seed_demo.py`."""
    args = _parse_args()
    db_path: Path = args.db
    db_path.parent.mkdir(parents=True, exist_ok=True)

    if db_path.exists():
        if not args.reset:
            print(f"Database already exists: {db_path} (pass --reset to overwrite)")
            return 1
        db_path.unlink()

    repo = SqliteRepository(db_path)
    try:
        service = ServiceNgkos(repo)
        summary = seed_demo_data(service)
    finally:
        repo.close()

    print(
        f"Seeded demo DB at {db_path}: "
        f"+{summary.accounts} accounts, {summary.transactions} transactions, "
        f"{summary.budgets} budgets, {summary.bills} bills, "
        f"{summary.plan_groups} plan groups, {summary.plans} plans."
    )
    print(f"Launch TUI: uv --directory apps/cli run ngkos --db {db_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
