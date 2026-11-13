from __future__ import annotations

import numpy as np


def allocate(requested: np.ndarray, free_capacity: int, order: np.ndarray) -> np.ndarray:
    """Grant requested quantities in the given product order until capacity runs out."""
    raise NotImplementedError("allocate")
