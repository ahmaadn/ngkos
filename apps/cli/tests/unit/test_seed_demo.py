"""Unit tests for the demo database seeder."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.storage.sqlite.repository import SqliteRepository

CLI_ROOT = Path(__file__).resolve().parents[2]
if str(CLI_ROOT) not in sys.path:
    sys.path.insert(0, str(CLI_ROOT))

from tools.seed_demo import seed_demo_data  # noqa: E402


def test_seed_demo_data_populates_all_domains() -> None:
    repo = SqliteRepository(":memory:")
    try:
        service = ServiceNgkos(repo, time=lambda: date(2026, 12, 12))
        summary = seed_demo_data(service)

        assert summary.transactions > 0
        assert len(service.list_accounts(include_inactive=False)) >= 6
        assert len(service.list_month_transactions(date(2026, 12, 1))) > 0
        assert len(service.list_month_transactions(date(2026, 11, 1))) > 0
        assert len(service.list_budget_statuses(date(2026, 12, 1))) == summary.budgets
        assert len(service.list_recurring_bills(date(2026, 12, 1))) == summary.bills
        assert len(service.list_plans(include_archived_groups=True)) == summary.plans
    finally:
        repo.close()
