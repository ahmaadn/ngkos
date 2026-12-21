"""Date and calendar helper utilities."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Literal

from ngkos_cli import config

__all__ = (
    "days_elapsed_in_month",
    "end_of_month",
    "format_date",
    "format_month_key",
    "month_name",
    "shift_month",
    "start_of_month",
    "track_hour_window",
    "track_period_range",
)


def start_of_month(target_date: date) -> date:
    """Return the first day of the same month."""
    return target_date.replace(day=1)


def end_of_month(target_date: date) -> date:
    """Return the last day of the same month."""
    return shift_month(start_of_month(target_date), 1) - timedelta(days=1)


def shift_month(month: date, offset: int) -> date:
    """Shift `month` by `offset` months (can be negative); returns the 1st day."""
    index = month.year * 12 + (month.month - 1) + offset
    return date(index // 12, index % 12 + 1, 1)


def format_month_key(target_date: date) -> str:
    """Format a date as `YYYY-MM`."""
    return f"{target_date:%Y-%m}"


def month_name(month: date) -> str:
    """Format a month as localized text, e.g. `November 2026`."""
    return f"{config.MONTH_NAMES[month.month - 1]} {month.year}"


def format_date(target_date: date) -> str:
    """Format a date as short localized text, e.g. `Kam 19 Nov`."""
    return (
        f"{config.DAY_NAMES[target_date.weekday()]} "
        f"{target_date.day:02d} {config.MONTH_NAMES[target_date.month - 1][:3]}"
    )


def days_elapsed_in_month(month: date, today: date) -> int:
    """Return the number of elapsed days in `month` relative to `today` (minimum 1)."""
    first_of_month = start_of_month(month)
    current_month = start_of_month(today)
    if first_of_month == current_month:
        return max(1, today.day)
    if first_of_month < current_month:
        return (shift_month(first_of_month, 1) - first_of_month).days
    return 1


def track_hour_window(
    period: Literal["12h", "24h"],
    now: datetime,
) -> tuple[datetime, datetime, datetime, datetime]:
    """Compute rolling current and previous datetime windows for hour-based periods.

    Returns:
        Tuple ``(start, end, prev_start, prev_end)`` where ``end`` is ``now`` and
        ``prev_end`` is ``start`` (half-open comparison for the previous window).
    """
    hours = 12 if period == "12h" else 24
    delta = timedelta(hours=hours)
    start = now - delta
    prev_start = start - delta
    return (start, now, prev_start, start)


def track_period_range(
    period: Literal["12h", "24h", "7d", "30d", "month", "3m", "year", "all"],
    reference_month: date,
    *,
    today: date | None = None,
) -> tuple[date | None, date | None, date | None, date | None]:
    """Compute closed current and previous date intervals for a track period.

    Args:
        period: One of ``12h``, ``24h``, ``7d``, ``30d``, ``month``, ``3m``, ``year``, or ``all``.
        reference_month: Anchor date whose calendar month defines month/3m/year windows.
        today: Anchor date for rolling day/hour windows (defaults to ``reference_month``).

    Returns:
        Tuple ``(date_from, date_to, prev_date_from, prev_date_to)``. Returns all
        ``None`` values when ``period`` is ``all``.
    """
    day_anchor = today or reference_month
    if period == "all":
        return (None, None, None, None)

    if period in ("12h", "24h"):
        return (
            day_anchor - timedelta(days=1),
            day_anchor,
            day_anchor - timedelta(days=2),
            day_anchor - timedelta(days=1),
        )

    if period in ("7d", "30d"):
        days = 7 if period == "7d" else 30
        date_to = day_anchor
        date_from = date_to - timedelta(days=days - 1)
        prev_to = date_from - timedelta(days=1)
        prev_from = prev_to - timedelta(days=days - 1)
        return (date_from, date_to, prev_from, prev_to)

    anchor = start_of_month(reference_month)
    if period == "month":
        date_from = anchor
        date_to = end_of_month(anchor)
        prev_month = shift_month(anchor, -1)
        return (date_from, date_to, prev_month, end_of_month(prev_month))

    if period == "3m":
        date_from = shift_month(anchor, -2)
        date_to = end_of_month(anchor)
        prev_from = shift_month(anchor, -5)
        prev_to = end_of_month(shift_month(anchor, -3))
        return (date_from, date_to, prev_from, prev_to)

    # period == "year"
    date_from = date(anchor.year, 1, 1)
    date_to = date(anchor.year, 12, 31)
    prev_from = date(anchor.year - 1, 1, 1)
    prev_to = date(anchor.year - 1, 12, 31)
    return (date_from, date_to, prev_from, prev_to)
