from __future__ import annotations

import numpy as np


def promotion_demand(base_means: np.ndarray, days: int, product_mask: np.ndarray,
                     start_day: int, end_day: int, multiplier: float,
                     rng: np.random.Generator) -> np.ndarray:
    """Poisson demand with means multiplied on promoted days and products."""
    raise NotImplementedError("promotion_demand")
