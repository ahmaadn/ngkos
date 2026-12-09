"""Unit tests for input parsers and currency formatting helpers."""

from __future__ import annotations

from datetime import date

import pytest

from ngkos_cli.cli.parser import parse_amount, parse_date, parse_due_day, parse_month
from ngkos_cli.exceptions import InvalidInputError
from ngkos_cli.utils.formatting import format_rupiah


def test_parse_amount_variants() -> None:
    assert parse_amount("25000") == 25000
    assert parse_amount("Rp 15.000") == 15000
    assert parse_amount("25rb") == 25000
    assert parse_amount("1,5jt") == 1500000
    assert parse_amount("2k") == 2000
    assert parse_amount("0", allow_zero=True) == 0
    assert parse_amount("-5000", allow_negative=True) == -5000
    with pytest.raises(InvalidInputError):
        parse_amount("0")
    with pytest.raises(InvalidInputError):
        parse_amount("abc")


def test_parse_date_and_month(fixed_today: date) -> None:
    assert parse_date("", fixed_today) == fixed_today
    assert parse_date("kemarin", fixed_today) == date(2026, 11, 25)
    assert parse_date("19/11", fixed_today) == date(2026, 11, 19)
    assert parse_date("19-11-2026", fixed_today) == date(2026, 11, 19)
    assert parse_month("2026-11", fixed_today) == date(2026, 11, 1)
    assert parse_month(None, fixed_today) == date(2026, 11, 1)
    assert parse_due_day("15") == 15
    with pytest.raises(InvalidInputError):
        parse_due_day("32")


def test_format_rupiah() -> None:
    assert format_rupiah(15000) == "Rp 15.000"
    assert format_rupiah(-15000) == "Rp -15.000"
