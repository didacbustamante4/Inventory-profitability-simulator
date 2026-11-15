import pytest

from inventory_sim.money import discounted_cents, format_cents, to_cents


@pytest.mark.parametrize("text, cents", [
    ("1.15", 115), ("1832.50", 183250), ("2", 200), ("0.29", 29),
    ("1.234", 123), ("1.235", 124), ("0.005", 1), ("0.004", 0),
])
def test_to_cents_is_exact_and_rounds_half_up(text, cents):
    assert to_cents(text) == cents


@pytest.mark.parametrize("cents, text", [(183250, "1832.50"), (5, "0.05"), (-5, "-0.05"), (0, "0.00")])
def test_format_cents(cents, text):
    assert format_cents(cents) == text


@pytest.mark.parametrize("price, discount, expected", [
    (250, 0.10, 225), (80, 0.10, 72), (125, 0.10, 113), (5, 0.5, 3), (99, 0.15, 84), (250, 0.0, 250), (1, 0.6, 0),
])
def test_discounted_cents_rounds_half_up(price, discount, expected):
    assert discounted_cents(price, discount) == expected
