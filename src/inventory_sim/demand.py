from __future__ import annotations

import numpy as np


def estimate_daily_means(units: np.ndarray) -> np.ndarray:
    """Mean daily demand per product from a (history_days, products) array."""
    units = np.asarray(units)
    if units.ndim != 2 or units.shape[0] == 0:
        raise ValueError("units must be a non-empty (history_days, products) array")
    return units.mean(axis=0)


def generate_demand(means: np.ndarray, days: int, rng: np.random.Generator) -> np.ndarray:
    """Poisson demand array of shape (days, products)."""
    if days <= 0:
        raise ValueError("days must be positive")
    means = np.asarray(means, dtype=float)
    return rng.poisson(lam=means, size=(days, means.size))
