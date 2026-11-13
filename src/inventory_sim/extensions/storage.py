from __future__ import annotations

from collections.abc import Callable

import numpy as np


def allocate(requested: np.ndarray, free_capacity: int, order: np.ndarray) -> np.ndarray:
    """Grant requested quantities in the given product order until capacity runs out."""
    raise NotImplementedError("allocate")


def capacity_limiter(capacity_units: int, order: np.ndarray,
                     ) -> Callable[[np.ndarray, np.ndarray], np.ndarray]:
    """Build simulate's limit_orders hook, keeping closing stock plus orders within capacity."""
    raise NotImplementedError("capacity_limiter")
