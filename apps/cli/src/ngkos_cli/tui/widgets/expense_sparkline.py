"""Reusable daily expense sparkline widget."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from rich.text import Text
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Sparkline, Static

from ngkos_cli.domain.models import Transaction
from ngkos_cli.utils.dates import shift_month, start_of_month
from ngkos_cli.utils.formatting import format_rupiah


class ExpenseSparkline(Widget):
    """Sparkline chart summarizing daily expenses across a calendar month.

    Attributes:
        compact: When True, uses a single-row sparkline and hides empty-state text.
    """

    DEFAULT_CSS = """
    ExpenseSparkline {
        height: auto;
    }
    ExpenseSparkline Sparkline {
        height: 2;
    }
    ExpenseSparkline.compact Sparkline {
        height: 1;
    }
    ExpenseSparkline Sparkline > .sparkline--min-color {
        color: $accent 25%;
    }
    ExpenseSparkline Sparkline > .sparkline--max-color {
        color: $error;
    }
    ExpenseSparkline #sparkline-caption {
        color: $text-muted;
        height: auto;
        margin-top: 1;
    }
    ExpenseSparkline.compact #sparkline-caption {
        margin-top: 0;
    }
    """

    def __init__(self, *, compact: bool = False, id: str | None = None) -> None:
        super().__init__(id=id, classes="compact" if compact else None)
        self._compact = compact

    def compose(self) -> ComposeResult:
        yield Sparkline(summary_function=max)
        yield Static(id="sparkline-caption")

    def update_from_transactions(self, month: date, transactions: Sequence[Transaction]) -> None:
        """Compute daily expense totals for `month` and refresh the sparkline."""
        first_day = start_of_month(month)
        days_count = (shift_month(first_day, 1) - first_day).days
        daily_totals = [0] * days_count

        for tx in transactions:
            if tx.type == "expense" and 1 <= tx.transaction_date.day <= days_count:
                daily_totals[tx.transaction_date.day - 1] += tx.amount

        peak_amount = max(daily_totals)
        sparkline = self.query_one(Sparkline)
        caption = self.query_one("#sparkline-caption", Static)

        if peak_amount <= 0:
            sparkline.display = False
            if self._compact:
                self.display = False
            else:
                self.display = True
                caption.update(Text("Belum ada pengeluaran bulan ini."))
            return

        self.display = True
        sparkline.display = True
        sparkline.data = [float(total) for total in daily_totals]
        peak_day = daily_totals.index(peak_amount) + 1
        caption.update(
            f"Hari 1–{days_count} · puncak tgl {peak_day} ({format_rupiah(peak_amount)})"
        )
