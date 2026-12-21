"""Automated Textual TUI integration tests."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path

from textual.widgets import DataTable, Input, SelectionList

from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.storage.sqlite.repository import SqliteRepository
from ngkos_cli.tui.app import NgkosApp
from ngkos_cli.tui.screens.accounts import AccountsScreen
from ngkos_cli.tui.screens.bills import BillsScreen
from ngkos_cli.tui.screens.budgets import BudgetsScreen
from ngkos_cli.tui.screens.categories import CategoriesScreen
from ngkos_cli.tui.screens.confirm import ConfirmModal
from ngkos_cli.tui.screens.export import ExportScreen
from ngkos_cli.tui.screens.menu import MenuScreen
from ngkos_cli.tui.screens.plans.detail import PlanDetailScreen
from ngkos_cli.tui.screens.plans.forms import (
    PlanBuyScreen,
    PlanFormScreen,
    PlanLinkFormScreen,
)
from ngkos_cli.tui.screens.plans.groups import PlanGroupFormScreen, PlanGroupsScreen
from ngkos_cli.tui.screens.plans.list_screen import PlansScreen
from ngkos_cli.tui.screens.settings import SettingsScreen
from ngkos_cli.tui.screens.summary import SummaryScreen
from ngkos_cli.tui.screens.tracks.detail import TrackDetailScreen
from ngkos_cli.tui.screens.tracks.forms import TrackFormScreen
from ngkos_cli.tui.screens.tracks.list_screen import TracksScreen
from ngkos_cli.tui.screens.transaction_detail import TransactionDetailScreen
from ngkos_cli.tui.screens.transaction_form import TransactionFormScreen
from ngkos_cli.tui.screens.transactions import TransactionsScreen
from ngkos_cli.tui.widgets.track_card import TrackCard


class TuiIntegrationTests(unittest.IsolatedAsyncioTestCase):
    """Verify all minimalist TUI screens and primary interactive flows."""

    async def test_navigation_and_crud_flows(self) -> None:
        repo = SqliteRepository(":memory:")
        service = ServiceNgkos(repo, time=lambda: date(2026, 11, 26))
        app = NgkosApp(service)

        try:
            async with app.run_test(size=(110, 32)) as pilot:
                self.assertIsInstance(app.screen, MenuScreen)

                # Open expense form via shortcut 'a', fill fields, and submit via Enter on #tx-date
                await pilot.press("a")
                self.assertIsInstance(app.screen, TransactionFormScreen)
                app.screen.query_one("#amount", Input).value = "25rb"
                app.screen.query_one("#note", Input).value = "Makan malam"
                app.screen.query_one("#tx-date", Input).focus()
                await pilot.press("enter")
                await pilot.pause()

                self.assertIsInstance(app.screen, MenuScreen)
                self.assertEqual(service.get_total_balance(), -25_000)

                # Summary screen
                await pilot.press("r")
                self.assertIsInstance(app.screen, SummaryScreen)
                await pilot.press("escape")
                self.assertIsInstance(app.screen, MenuScreen)

                # Transactions screen + delete via ConfirmModal
                await pilot.press("t")
                self.assertIsInstance(app.screen, TransactionsScreen)
                table = app.screen.query_one(DataTable)
                self.assertEqual(table.row_count, 1)

                await pilot.press("d")
                self.assertIsInstance(app.screen, ConfirmModal)
                await pilot.press("y")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionsScreen)
                self.assertEqual(app.screen.query_one(DataTable).row_count, 0)
                await pilot.press("escape")
                self.assertIsInstance(app.screen, MenuScreen)

                # Budgets, Bills, Accounts, Categories screens
                for key, expected_cls in (
                    ("b", BudgetsScreen),
                    ("g", BillsScreen),
                    ("k", AccountsScreen),
                    ("c", CategoriesScreen),
                ):
                    await pilot.press(key)
                    self.assertIsInstance(app.screen, expected_cls)
                    await pilot.press("escape")
                    self.assertIsInstance(app.screen, MenuScreen)

                # Export screen
                with tempfile.TemporaryDirectory() as tmp:
                    out_csv = Path(tmp) / "tui-export.csv"
                    await pilot.press("x")
                    self.assertIsInstance(app.screen, ExportScreen)
                    path_input = app.screen.query_one("#path", Input)
                    path_input.value = str(out_csv)
                    path_input.focus()
                    await pilot.press("enter")
                    await pilot.pause()
                    self.assertTrue(out_csv.is_file())
                    await pilot.press("escape")
                    self.assertIsInstance(app.screen, MenuScreen)

                # Plans flow: create group -> create plan -> view detail & add link -> buy plan
                await pilot.press("p")
                self.assertIsInstance(app.screen, PlansScreen)

                # Open PlanGroupsScreen with 'G' and add a new group
                await pilot.press("G")
                self.assertIsInstance(app.screen, PlanGroupsScreen)
                await pilot.press("a")
                self.assertIsInstance(app.screen, PlanGroupFormScreen)
                app.screen.query_one("#name", Input).value = "Kamar Baru"
                app.screen.query_one("#sort-order", Input).focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertIsInstance(app.screen, PlanGroupsScreen)
                await pilot.press("escape")
                self.assertIsInstance(app.screen, PlansScreen)

                # Add plan via 'a'
                await pilot.press("a")
                self.assertIsInstance(app.screen, PlanFormScreen)
                app.screen.query_one("#name", Input).value = "Meja Lipat"
                app.screen.query_one("#min-budget", Input).value = "150rb"
                app.screen.query_one("#max-budget", Input).value = "250rb"
                app.screen.query_one("#initial-url", Input).value = "https://tokopedia.com/meja"
                app.screen.query_one("#note", Input).focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertIsInstance(app.screen, PlansScreen)
                self.assertEqual(app.screen.query_one(DataTable).row_count, 1)

                # Open PlanDetailScreen via 'l' and add second link
                await pilot.press("l")
                self.assertIsInstance(app.screen, PlanDetailScreen)
                self.assertEqual(app.screen.query_one(DataTable).row_count, 1)

                await pilot.press("a")
                self.assertIsInstance(app.screen, PlanLinkFormScreen)
                app.screen.query_one("#link-title", Input).value = "Shopee"
                app.screen.query_one("#url", Input).value = "https://shopee.co.id/meja"
                app.screen.query_one("#listed-price", Input).value = "210rb"
                app.screen.query_one("#listed-price", Input).focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertIsInstance(app.screen, PlanDetailScreen)
                self.assertEqual(app.screen.query_one(DataTable).row_count, 2)

                # Mark bought via 'b'
                await pilot.press("b")
                self.assertIsInstance(app.screen, PlanBuyScreen)
                app.screen.query_one("#actual-price", Input).value = "205rb"
                app.screen.query_one("#note", Input).focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertIsInstance(app.screen, PlanDetailScreen)
                bought_plans = service.list_plans(status="bought")
                self.assertEqual(len(bought_plans), 1)
                self.assertEqual(bought_plans[0].actual_price, 205_000)

                await pilot.press("escape")
                self.assertIsInstance(app.screen, PlansScreen)
                await pilot.press("escape")
                self.assertIsInstance(app.screen, MenuScreen)

                # Settings screen + reset all data with ConfirmModal
                service.record_transaction("income", "100rb", "Sisa", "2026-11-26", category="gaji")
                self.assertNotEqual(service.get_total_balance(), 0)

                await pilot.press("s")
                self.assertIsInstance(app.screen, SettingsScreen)

                # Cancel reset in ConfirmModal
                await pilot.press("r")
                self.assertIsInstance(app.screen, ConfirmModal)
                await pilot.press("escape")
                self.assertIsInstance(app.screen, SettingsScreen)
                self.assertNotEqual(service.get_total_balance(), 0)

                # Confirm reset in ConfirmModal
                await pilot.press("r")
                self.assertIsInstance(app.screen, ConfirmModal)
                await pilot.press("y")
                await pilot.pause()
                self.assertIsInstance(app.screen, SettingsScreen)
                self.assertEqual(service.get_total_balance(), 0)
                self.assertEqual(service.list_transactions(), [])
                self.assertEqual(service.list_accounts(include_inactive=True), [])
                self.assertEqual(service.list_categories(include_inactive=True), [])
                self.assertEqual(service.list_plan_groups(include_archived=True), [])

                await pilot.press("escape")
                self.assertIsInstance(app.screen, MenuScreen)
        finally:
            service.close()

    async def test_tracks_screen_flow_and_non_destructive_delete(self) -> None:
        repo = SqliteRepository(":memory:")
        service = ServiceNgkos(repo, time=lambda: date(2026, 11, 26))
        service.record_transaction(
            "expense", 45_000, "Sate ayam", "2026-11-10", category="Makan & Minum"
        )
        service.record_transaction(
            "expense", 15_000, "Es teh", "2026-11-12", category="Jajan & Nongkrong"
        )
        food_cat = service.resolve_category("Makan & Minum", "expense")
        snack_cat = service.resolve_category("Jajan & Nongkrong", "expense")
        app = NgkosApp(service)

        try:
            async with app.run_test(size=(120, 36)) as pilot:
                await pilot.press("v")
                await pilot.pause()
                self.assertIsInstance(app.screen, TracksScreen)

                # Create a track via form toggling multiple categories + filtering
                await pilot.press("a")
                await pilot.pause()
                self.assertIsInstance(app.screen, TrackFormScreen)
                app.screen.query_one("#name", Input).value = "Konsumsi"
                selection_list = app.screen.query_one("#category-list", SelectionList)
                selection_list.focus()
                await pilot.press("space", "down", "space")
                await pilot.pause()
                selected_before_filter = set(selection_list.selected)
                self.assertEqual(len(selected_before_filter), 2)

                # Filter to two more categories and add them without losing previous picks
                filter_input = app.screen.query_one("#category-filter", Input)
                filter_input.value = "makan"
                await pilot.pause()
                selection_list.focus()
                await pilot.press("space")
                await pilot.pause()
                filter_input.value = "jajan"
                await pilot.pause()
                selection_list.focus()
                await pilot.press("space")
                await pilot.pause()
                filter_input.value = ""
                await pilot.pause()
                expected_ids = selected_before_filter | {food_cat.id, snack_cat.id}
                self.assertGreaterEqual(len(expected_ids), 3)

                await pilot.press("ctrl+s")
                await pilot.pause()

                self.assertIsInstance(app.screen, TracksScreen)
                saved_tracks = service.list_tracks()
                self.assertEqual(len(saved_tracks), 1)
                self.assertEqual(set(saved_tracks[0].category_ids), expected_ids)
                cards = list(app.screen.query(TrackCard))
                self.assertEqual(len(cards), 1)

                # Switch periods with number keys (1=12h, 3=7d, 5=month, 8=all)
                await pilot.press("1")
                await pilot.pause()
                await pilot.press("3")
                await pilot.pause()
                await pilot.press("8")
                await pilot.pause()
                await pilot.press("5")
                await pilot.pause()

                # Open detail screen from focused card (re-query after refresh)
                cards = list(app.screen.query(TrackCard))
                cards[0].focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertIsInstance(app.screen, TrackDetailScreen)
                detail_table = app.screen.query_one("#track-detail-table", DataTable)
                self.assertEqual(detail_table.row_count, 2)

                # Edit the newest underlying transaction (15rb -> 55rb) from track detail
                detail_table.focus()
                await pilot.press("e")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionFormScreen)
                app.screen.query_one("#amount", Input).value = "55rb"
                app.screen.query_one("#tx-date", Input).focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertIsInstance(app.screen, TrackDetailScreen)
                self.assertEqual(service.get_total_balance(), -100_000)

                # Delete track from detail screen via ConfirmModal
                await pilot.press("d")
                await pilot.pause()
                self.assertIsInstance(app.screen, ConfirmModal)
                await pilot.press("y")
                await pilot.pause()

                self.assertIsInstance(app.screen, TracksScreen)
                self.assertEqual(len(list(app.screen.query(TrackCard))), 0)
                # Underlying transactions remain intact
                self.assertEqual(len(service.list_transactions()), 2)
                self.assertEqual(service.get_total_balance(), -100_000)
        finally:
            service.close()

    async def test_parent_child_detail_screen_and_search_flow(self) -> None:
        repo = SqliteRepository(":memory:")
        service = ServiceNgkos(repo, time=lambda: date(2026, 11, 26))
        parent = service.record_transaction(
            "expense",
            100_000,
            "Superindo",
            "2026-11-26",
            account="E-Wallet",
            category="Kebutuhan Harian",
        )
        makan_cat = service.resolve_category("Makan & Minum", "expense")
        app = NgkosApp(service)

        try:
            async with app.run_test(size=(120, 36)) as pilot:
                # Open TransactionsScreen and press Enter on parent expense
                await pilot.press("t")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionsScreen)
                table = app.screen.query_one(DataTable)
                self.assertEqual(table.row_count, 1)

                table.focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionDetailScreen)

                # Add first detail item (72rb Beras 5kg)
                await pilot.press("a")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionFormScreen)
                app.screen.query_one("#amount", Input).value = "72rb"
                app.screen.query_one("#category").value = makan_cat.id  # type: ignore[attr-defined]
                app.screen.query_one("#note", Input).value = "Beras 5kg"
                app.screen.query_one("#note", Input).focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionDetailScreen)
                self.assertEqual(app.screen.query_one(DataTable).row_count, 1)
                self.assertEqual(service.get_transaction(parent.id).unallocated_amount, 28_000)

                # Use 'Isi sisa' ('s') to prefill remaining 28000
                await pilot.press("s")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionFormScreen)
                self.assertEqual(app.screen.query_one("#amount", Input).value, "28000")
                app.screen.query_one("#note", Input).value = "Sabun & sampo"
                app.screen.query_one("#note", Input).focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionDetailScreen)
                self.assertEqual(app.screen.query_one(DataTable).row_count, 2)
                self.assertEqual(service.get_transaction(parent.id).unallocated_amount, 0)

                # Over-allocate with another child -> Cancel first, then confirm raise parent
                await pilot.press("a")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionFormScreen)
                app.screen.query_one("#amount", Input).value = "10rb"
                app.screen.query_one("#note", Input).value = "Kantong belanja"
                app.screen.query_one("#note", Input).focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertIsInstance(app.screen, ConfirmModal)
                await pilot.press("escape")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionFormScreen)
                self.assertEqual(service.get_transaction(parent.id).amount, 100_000)

                # Re-submit and confirm raising parent
                app.screen.query_one("#note", Input).focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertIsInstance(app.screen, ConfirmModal)
                await pilot.press("y")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionDetailScreen)
                self.assertEqual(service.get_transaction(parent.id).amount, 110_000)
                self.assertEqual(app.screen.query_one(DataTable).row_count, 3)

                # Return to TransactionsScreen and search inside child note
                await pilot.press("escape")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionsScreen)
                search_bar = app.screen.query_one("#search-bar", Input)
                search_bar.value = "beras"
                await pilot.pause()
                self.assertEqual(app.screen.query_one(DataTable).row_count, 1)

                # Delete parent with children -> ConfirmModal -> cascades
                await pilot.press("d")
                await pilot.pause()
                self.assertIsInstance(app.screen, ConfirmModal)
                await pilot.press("y")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionsScreen)
                self.assertEqual(service.list_transactions(include_children=True), [])
        finally:
            service.close()

    async def test_tui_search_transfer_destination_and_archived_parent_detail(self) -> None:
        repo = SqliteRepository(":memory:")
        service = ServiceNgkos(repo, time=lambda: date(2026, 11, 26))
        service.record_transaction(
            "transfer",
            "50rb",
            "Top up saldo",
            "2026-11-20",
            account="Tunai",
            to_account="E-Wallet",
        )
        parent = service.record_transaction(
            "expense",
            "100rb",
            "Belanja arsip",
            "2026-11-21",
            account="E-Wallet",
            category="Kebutuhan Harian",
        )
        ewallet = service.resolve_account("E-Wallet", active_only=True)
        harian = service.resolve_category("Kebutuhan Harian", "expense", active_only=True)
        service.toggle_account(ewallet.id)
        service.toggle_category(harian.id)
        app = NgkosApp(service)

        try:
            async with app.run_test(size=(120, 36)) as pilot:
                await pilot.press("t")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionsScreen)

                # Search destination account name on transfer returns both transfer & expense
                search_bar = app.screen.query_one("#search-bar", Input)
                search_bar.value = "Top up"
                await pilot.pause()
                self.assertEqual(app.screen.query_one(DataTable).row_count, 1)

                search_bar.value = "E-Wallet"
                await pilot.pause()
                self.assertEqual(app.screen.query_one(DataTable).row_count, 2)

                # Open detail on parent with archived account & category, then add child safely
                search_bar.value = "Belanja arsip"
                await pilot.pause()
                self.assertEqual(app.screen.query_one(DataTable).row_count, 1)
                app.screen.query_one(DataTable).focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionDetailScreen)

                await pilot.press("a")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionFormScreen)
                app.screen.query_one("#amount", Input).value = "25rb"
                app.screen.query_one("#note", Input).value = "Item baru"
                app.screen.query_one("#note", Input).focus()
                await pilot.press("enter")
                await pilot.pause()
                self.assertIsInstance(app.screen, TransactionDetailScreen)
                self.assertEqual(len(service.list_transaction_children(parent.id)), 1)
        finally:
            service.close()


if __name__ == "__main__":
    unittest.main()
