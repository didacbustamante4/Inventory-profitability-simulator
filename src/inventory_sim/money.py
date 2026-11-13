from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal


def to_cents(text: str) -> int:
    """Convert a decimal money string such as "2.50" to integer cents, rounding half up."""
    return int((Decimal(text) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def round_cents(cents: float | Decimal) -> int:
    """Round an amount in cents to whole cents, with halves rounded away from zero."""
    return int(Decimal(str(cents)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def discounted_cents(price_cents: int, discount_fraction: float) -> int:
    """A price in cents after a fractional discount, rounded half up to whole cents."""
    return round_cents(price_cents * (1 - Decimal(str(discount_fraction))))


def format_cents(cents: int) -> str:
    """Format integer cents as a decimal money string such as "1832.50"."""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100}.{cents % 100:02d}"
