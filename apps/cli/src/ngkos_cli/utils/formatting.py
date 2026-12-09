"""Currency and text formatting helpers."""

from __future__ import annotations

from ngkos_cli import config

__all__ = ("format_rupiah", "format_signed_rupiah")


def format_rupiah(amount: int) -> str:
    """Format an integer amount in Rupiah, e.g. -15000 -> 'Rp -15.000'."""
    return f"{config.CURRENCY_PREFIX}{amount:,}".replace(",", ".")


def format_signed_rupiah(amount: int, tx_type: str) -> str:
    """Format an amount with an explicit directional prefix for transaction tables."""
    if tx_type == "income":
        return f"+{format_rupiah(amount)}"
    if tx_type == "expense":
        return f"-{format_rupiah(amount)}"
    return format_rupiah(amount)
