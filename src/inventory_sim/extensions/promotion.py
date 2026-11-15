from pathlib import Path

import numpy as np

from inventory_sim.config import PromotionSettings
from inventory_sim.money import discounted_cents, format_cents
from inventory_sim.validation import ValidationResult


def _promoted_rows(settings: PromotionSettings, days: int) -> slice:
    # The config guarantees 1 <= start_day <= end_day, but not that the window fits the array.
    if settings.end_day > days:
        raise ValueError(f"promotion ends on day {settings.end_day} but the run has {days} days")
    return slice(settings.start_day - 1, settings.end_day)


def promotion_demand(baseline: np.ndarray, means: np.ndarray, product_mask: np.ndarray,
                     settings: PromotionSettings, rng: np.random.Generator) -> np.ndarray:
    """Baseline demand with the promoted days and products scaled to the multiplier times the mean.

    A multiplier of 1 or more adds Poisson demand with mean (multiplier - 1) * mean. A smaller
    one keeps each baseline unit with probability multiplier. All other cells are unchanged.
    """
    multiplier = settings.demand_multiplier
    rows = _promoted_rows(settings, baseline.shape[0])
    demand = baseline.copy()
    promoted = demand[rows, product_mask]
    if multiplier >= 1:
        extra_means = (multiplier - 1) * np.asarray(means, dtype=float)[product_mask]
        promoted = promoted + rng.poisson(extra_means, size=promoted.shape)
    else:
        promoted = rng.binomial(promoted, multiplier)
    demand[rows, product_mask] = promoted
    return demand


def promotion_prices(selling_price_cents: np.ndarray, days: int, product_mask: np.ndarray,
                     settings: PromotionSettings) -> np.ndarray:
    """Prices shaped (days, products), discounted to whole cents on promoted days and products."""
    rows = _promoted_rows(settings, days)
    base = np.asarray(selling_price_cents, dtype=np.int64)
    prices = np.tile(base, (days, 1))
    prices[rows, product_mask] = [discounted_cents(int(price), settings.discount_fraction)
                                  for price in base[product_mask]]
    return prices


def check_promotion(result: ValidationResult, config_path: Path,
                    settings: PromotionSettings) -> None:
    """Record issues where the promotion settings do not fit the catalogue."""
    unknown = []
    too_cheap = []
    for product_id in sorted(settings.product_ids):
        product = result.products.get(product_id)
        if product is None:
            unknown.append(product_id)
            continue
        price = discounted_cents(product.selling_price_cents, settings.discount_fraction)
        if price < product.purchase_cost_cents:
            too_cheap.append(
                f"promotion.discount_fraction takes the price of {product_id!r} to "
                f"{format_cents(price)}, below its purchase cost "
                f"{format_cents(product.purchase_cost_cents)}"
            )
    if unknown:
        result.add_issue(config_path, None,
                         f"promotion.product_ids are not in the catalogue: {', '.join(unknown)}")
    for message in too_cheap:
        result.add_issue(config_path, None, message)
