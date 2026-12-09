"""Date and calendar helper utilities."""

from __future__ import annotations

from datetime import date

from ngkos_cli import config

__all__ = (
    "days_elapsed_in_month",
    "format_date",
    "format_month_key",
    "month_name",
    "shift_month",
    "start_of_month",
)


def start_of_month(target_date: date) -> date:
    """Return the first day of the same month."""
    return target_date.replace(day=1)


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
