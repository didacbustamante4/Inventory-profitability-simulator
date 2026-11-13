from __future__ import annotations

import numpy as np


def estimate_daily_means(units: np.ndarray) -> np.ndarray:
    """Mean daily demand per product from a (history_days, products) array."""
    raise NotImplementedError("estimate_daily_means")


def generate_demand(means: np.ndarray, days: int, rng: np.random.Generator) -> np.ndarray:
    """Poisson demand array of shape (days, products)."""
    raise NotImplementedError("generate_demand")
