"""Reusable trend sparkline widget for track time-series buckets."""

from __future__ import annotations

from collections.abc import Sequence

from rich.text import Text
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Sparkline, Static

from ngkos_cli.domain.models import TrackCategoryMode, TrackTimePoint
from ngkos_cli.utils.formatting import format_rupiah

__all__ = ("TrendBarChart",)


class TrendBarChart(Widget):
    """Sparkline chart summarizing daily or monthly totals for a transaction track."""

    DEFAULT_CSS = """
    TrendBarChart {
        height: auto;
    }
    TrendBarChart Sparkline {
        height: 2;
    }
    TrendBarChart Sparkline > .sparkline--min-color {
        color: $accent 25%;
    }
    TrendBarChart Sparkline > .sparkline--max-color {
        color: $error;
    }
    TrendBarChart.income Sparkline > .sparkline--max-color {
        color: $success;
    }
    TrendBarChart.mixed Sparkline > .sparkline--max-color {
        color: $accent;
    }
    TrendBarChart #trend-caption {
        color: $text-muted;
        height: auto;
        margin-top: 1;
    }
    """

    def compose(self) -> ComposeResult:
        yield Sparkline(summary_function=max)
        yield Static(id="trend-caption")

    def update_series(self, points: Sequence[TrackTimePoint], mode: TrackCategoryMode) -> None:
        """Refresh the sparkline data and peak caption from `TrackTimePoint` buckets."""
        self.set_class(mode == "income", "income")
        self.set_class(mode == "mixed", "mixed")

        sparkline = self.query_one(Sparkline)
        caption = self.query_one("#trend-caption", Static)

        if not points:
            sparkline.display = False
            caption.update(Text("Belum ada data tren pada periode ini."))
            return

        magnitudes = [abs(point.total_amount) for point in points]
        peak_value = max(magnitudes)
        if peak_value <= 0:
            sparkline.display = False
            caption.update(Text("Belum ada pergerakan transaksi pada periode ini."))
            return

        sparkline.display = True
        sparkline.data = [float(value) for value in magnitudes]
        peak_idx = magnitudes.index(peak_value)
        peak_point = points[peak_idx]
        first_label = points[0].label
        last_label = points[-1].label
        caption.update(
            f"{first_label}–{last_label} · puncak {peak_point.label} "
            f"({format_rupiah(peak_point.total_amount)})"
        )
