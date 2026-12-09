"""Input parsing and named-entity matching utilities."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import TypeVar

from ngkos_cli import config
from ngkos_cli.exceptions import InvalidInputError
from ngkos_cli.utils.dates import start_of_month

__all__ = (
    "parse_amount",
    "parse_date",
    "parse_due_day",
    "parse_month",
    "resolve_named_item",
)

T = TypeVar("T")


def parse_amount(
    text: str | int,
    *,
    allow_zero: bool = False,
    allow_negative: bool = False,
) -> int:
    """Convert amount input into an integer Rupiah value.

    Accepted examples: ``15000``, ``15.000``, ``Rp 15.000``, ``15rb``,
    ``15k``, ``1,5jt``, ``2juta``.

    Raises:
        InvalidInputError: If the format is invalid or out of allowed bounds.
    """
    if isinstance(text, int) and not isinstance(text, bool):
        value = text
    else:
        cleaned = str(text).strip().lower()
        is_negative = False
        if cleaned.startswith("-"):
            is_negative = True
            cleaned = cleaned[1:].strip()
        cleaned = cleaned.removeprefix("rp").strip()
        if cleaned.startswith("-"):
            is_negative = True
            cleaned = cleaned[1:].strip()

        match = config.PATTERN_AMOUNT.fullmatch(cleaned)
        if match is None:
            raise InvalidInputError(
                f"Nominal '{text}' tidak valid. Contoh: 25000, 25rb, 1,5jt"
            )
        value = _calculate_amount(match.group("number"), match.group("suffix"))
        if is_negative:
            value = -value

    if value < 0 and not allow_negative:
        raise InvalidInputError("Nominal tidak boleh negatif.")
    if value == 0 and not allow_zero:
        raise InvalidInputError("Nominal harus lebih dari 0.")
    return value


def _calculate_amount(number: str, suffix: str | None) -> int:
    if suffix is None:
        digits = number.replace(".", "").replace(",", "")
        return int(digits) if digits else 0
    try:
        decimal_val = Decimal(number.replace(",", "."))
    except InvalidOperation as err:
        raise InvalidInputError(f"Angka '{number}' tidak valid.") from err
    return int(decimal_val * config.SUFFIX_AMOUNT[suffix.lower()])


def parse_date(text: str | date, today: date) -> date:
    """Convert date text or `date` into a `date` instance.

    Accepted: empty/``hari ini``/``today``, ``kemarin``/``yesterday``,
    ``besok``/``tomorrow``, ``2026-11-19``, ``19/11/2026``, ``19-11-2026``,
    ``19/11`` (current year).

    Raises:
        InvalidInputError: If the format is unrecognized or invalid.
    """
    if isinstance(text, date):
        return text
    value = text.strip().lower()
    if value in ("", "hari ini", "today"):
        return today
    if value in ("kemarin", "yesterday"):
        return today - timedelta(days=1)
    if value in ("besok", "tomorrow"):
        return today + timedelta(days=1)
    try:
        return _date_from_pattern(value, today)
    except ValueError as err:
        raise InvalidInputError(
            f"Tanggal '{text}' tidak valid. Contoh: 2026-11-19, 19/11, kemarin"
        ) from err


def _date_from_pattern(value: str, today: date) -> date:
    if (full := config.PATTERN_LONG_DATE.fullmatch(value)) is not None:
        day, month, year = (int(part) for part in full.groups())
        return date(year, month, day)
    if (short := config.PATTERN_SHORT_DATE.fullmatch(value)) is not None:
        day, month = (int(part) for part in short.groups())
        return date(today.year, month, day)
    return date.fromisoformat(value)


def parse_month(text: str | date | None, today: date) -> date:
    """Convert `'YYYY-MM'` into the 1st day of that month; `None` -> current month."""
    if text is None:
        return start_of_month(today)
    if isinstance(text, date):
        return start_of_month(text)
    cleaned = text.strip()
    if not cleaned:
        return start_of_month(today)
    match = config.PATTERN_MONTH.fullmatch(cleaned)
    if match is None:
        raise InvalidInputError(f"Bulan '{text}' tidak valid. Gunakan format YYYY-MM.")
    year, month = int(match.group(1)), int(match.group(2))
    if not 1 <= month <= 12:
        raise InvalidInputError(f"Bulan '{month}' di luar rentang 1-12.")
    return date(year, month, 1)


def parse_due_day(value: int | str) -> int:
    """Validate a recurring bill due day between 1 and 31."""
    try:
        day = int(value)
    except (TypeError, ValueError) as err:
        raise InvalidInputError(f"Tanggal jatuh tempo '{value}' harus angka 1-31.") from err
    if not 1 <= day <= 31:
        raise InvalidInputError(f"Tanggal jatuh tempo '{day}' harus antara 1 dan 31.")
    return day


def resolve_named_item(
    query: str | int,
    items: Sequence[T],
    *,
    get_id: Callable[[T], int],
    get_name: Callable[[T], str],
    entity_label: str,
    allow_id: bool = True,
) -> T:
    """Match an item by ID, exact name, prefix, or substring (case-insensitive).

    Raises:
        InvalidInputError: If no item matches or multiple items match ambiguously.
    """
    raw = str(query).strip()
    if not raw:
        options = ", ".join(get_name(item) for item in items) or "-"
        raise InvalidInputError(f"{entity_label} tidak boleh kosong. Pilihan: {options}")

    if allow_id:
        id_token = raw[1:] if raw.startswith("#") else raw
        if id_token.isdigit():
            target_id = int(id_token)
            for item in items:
                if get_id(item) == target_id:
                    return item

    key = raw.lower()
    rules: tuple[Callable[[str], bool], ...] = (
        lambda name: name.lower() == key,
        lambda name: name.lower().startswith(key),
        lambda name: key in name.lower(),
    )
    for matcher in rules:
        candidates = [item for item in items if matcher(get_name(item))]
        if len(candidates) == 1:
            return candidates[0]
        if len(candidates) > 1:
            matched_names = ", ".join(get_name(item) for item in candidates)
            raise InvalidInputError(
                f"{entity_label} '{query}' ambigu ({matched_names})."
            )

    available = ", ".join(get_name(item) for item in items) or "-"
    raise InvalidInputError(
        f"{entity_label} '{query}' tidak ditemukan. Pilihan: {available}"
    )
