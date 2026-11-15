import numpy as np


def estimate_daily_means(units: np.ndarray) -> np.ndarray:
    """Mean daily demand per product from a (history_days, products) array."""
    return units.mean(axis=0)


def generate_demand(means: np.ndarray, days: int, rng: np.random.Generator) -> np.ndarray:
    """Poisson demand array of shape (days, products)."""
    return rng.poisson(lam=means, size=(days, means.size))
