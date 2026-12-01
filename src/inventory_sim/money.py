from decimal import ROUND_HALF_UP, Decimal


MAX_MONEY_CENTS = 100_000_000


def to_cents(text: str) -> int:
    """Convert a decimal money string such as "2.50" to integer cents, rounding half up."""
    return int((Decimal(text) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def discounted_cents(price_cents: int, discount_fraction: float) -> int:
    """A price in cents after a fractional discount, rounded half up to whole cents."""
    discounted = price_cents * (1 - Decimal(str(discount_fraction)))
    return int(discounted.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def mean_cents(total_cents: int, count: int) -> int:
    """Mean of integer-cent results, rounded half up to one cent for display."""
    mean = Decimal(total_cents) / count
    return int(mean.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_cents(cents: int) -> str:
    """Format integer cents as a decimal money string such as "1832.50"."""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100}.{cents % 100:02d}"
