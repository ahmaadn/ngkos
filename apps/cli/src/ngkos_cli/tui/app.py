"""Main Textual TUI application controller for ngkos."""

from __future__ import annotations

from collections.abc import Callable

from textual.app import App

from ngkos_cli import config
from ngkos_cli.config import TransactionType
from ngkos_cli.domain.models import Transaction
from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.tui import messages, themes
from ngkos_cli.utils.dates import start_of_month
from ngkos_cli.utils.formatting import format_rupiah


class NgkosApp(App[None]):
    """Minimalist screen-based TUI application for ngkos."""

    TITLE = config.TUI_TITLE
    ENABLE_COMMAND_PALETTE = False
    CSS = themes.CSS

    def __init__(self, service: ServiceNgkos) -> None:
        super().__init__()
        self._service = service
        self.active_month = start_of_month(self._service.today())
        self.register_theme(themes.DEFAULT_THEME)
        self.theme = themes.DEFAULT_THEME.name

    @property
    def service(self) -> ServiceNgkos:
        """Return the underlying `ServiceNgkos` instance."""
        return self._service

    def on_mount(self) -> None:
        """Push the minimalist vertical main menu on startup."""
        from ngkos_cli.tui.screens.menu import MenuScreen

        self.push_screen(MenuScreen())

    def open_transaction_form(
        self,
        tx_type: TransactionType,
        *,
        initial: Transaction | None = None,
        parent: Transaction | None = None,
        prefill_amount: int | None = None,
        on_saved: Callable[[], None] | None = None,
    ) -> None:
        """Open the transaction form screen and refresh caller state on save."""

        def handle_result(saved: Transaction | None) -> None:
            if saved is None:
                return
            self.active_month = start_of_month(saved.transaction_date)
            if on_saved is not None:
                on_saved()
            is_detail = saved.parent_transaction_id is not None
            if initial is None:
                label = saved.category_name or "Transfer"
                template = messages.NOTIFY_DETAIL_SAVED if is_detail else messages.NOTIFY_TX_SAVED
                self.notify(template.format(label=label, amount=format_rupiah(saved.amount)))
            else:
                self.notify(
                    messages.NOTIFY_DETAIL_UPDATED if is_detail else messages.NOTIFY_TX_UPDATED
                )

            if saved.type == "expense" and saved.category_id is not None:
                budget_status = self._service.get_budget_alert(
                    saved.category_id, saved.transaction_date
                )
                if budget_status is not None:
                    if budget_status.usage_percent >= 100.0:
                        self.notify(
                            messages.NOTIFY_BUDGET_EXCEEDED.format(
                                category=budget_status.category_name,
                                percent=budget_status.usage_percent,
                            ),
                            severity="error",
                        )
                    elif budget_status.usage_percent >= config.BUDGET_WARNING_PERCENT:
                        self.notify(
                            messages.NOTIFY_BUDGET_WARNING.format(
                                category=budget_status.category_name,
                                percent=budget_status.usage_percent,
                            ),
                            severity="warning",
                        )

        from ngkos_cli.tui.screens.transaction_form import TransactionFormScreen

        self.push_screen(
            TransactionFormScreen(
                self._service,
                tx_type,
                initial,
                parent=parent,
                prefill_amount=prefill_amount,
            ),
            handle_result,
        )

    def open_transaction_detail(
        self,
        transaction_id: int,
        *,
        on_changed: Callable[[], None] | None = None,
    ) -> None:
        """Open the parent-child detail screen for an expense transaction."""
        from ngkos_cli.tui.screens.transaction_detail import TransactionDetailScreen

        self.push_screen(TransactionDetailScreen(transaction_id, on_changed=on_changed))

    def open_summary(self) -> None:
        """Open the monthly summary and account balance screen."""
        from ngkos_cli.tui.screens.summary import SummaryScreen

        self.push_screen(SummaryScreen())

    def open_transactions(self) -> None:
        """Open the transaction history browser screen."""
        from ngkos_cli.tui.screens.transactions import TransactionsScreen

        self.push_screen(TransactionsScreen())

    def open_tracks(self) -> None:
        """Open the grouped transaction tracks analytics screen."""
        from ngkos_cli.tui.screens.tracks.list_screen import TracksScreen

        self.push_screen(TracksScreen())

    def open_budgets(self) -> None:
        """Open the monthly budget management screen."""
        from ngkos_cli.tui.screens.budgets import BudgetsScreen

        self.push_screen(BudgetsScreen())

    def open_bills(self) -> None:
        """Open the recurring bills management screen."""
        from ngkos_cli.tui.screens.bills import BillsScreen

        self.push_screen(BillsScreen())

    def open_plans(self) -> None:
        """Open the grouped future purchase plans screen."""
        from ngkos_cli.tui.screens.plans.list_screen import PlansScreen

        self.push_screen(PlansScreen())

    def open_accounts(self) -> None:
        """Open the account management screen."""
        from ngkos_cli.tui.screens.accounts import AccountsScreen

        self.push_screen(AccountsScreen())

    def open_categories(self) -> None:
        """Open the category management screen."""
        from ngkos_cli.tui.screens.categories import CategoriesScreen

        self.push_screen(CategoriesScreen())

    def open_export(self) -> None:
        """Open the data export screen."""
        from ngkos_cli.tui.screens.export import ExportScreen

        self.push_screen(ExportScreen())

    def open_settings(self) -> None:
        """Open the application settings screen."""
        from ngkos_cli.tui.screens.settings import SettingsScreen

        self.push_screen(SettingsScreen())
