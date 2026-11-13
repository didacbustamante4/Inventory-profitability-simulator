from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from inventory_sim.policies import ReplenishmentPolicy


@dataclass
class SimulationResult:
    """Daily values per product, each array shaped (days, products).

    opening_stock is the stock before the morning arrival, so closing_stock equals
    opening_stock + arrivals - units_sold. orders[d] is placed at the end of day d and
    arrives the next morning, so the last row is still outstanding when the run ends.
    """

    policy_name: str
    opening_stock: np.ndarray
    arrivals: np.ndarray
    demand: np.ndarray
    units_sold: np.ndarray
    lost_sales: np.ndarray
    closing_stock: np.ndarray
    orders: np.ndarray

    @property
    def outstanding_orders(self) -> np.ndarray:
        return self.orders[-1]


def simulate(initial_stock: np.ndarray, demand: np.ndarray,
             policies: list[ReplenishmentPolicy],
             limit_orders: Callable[[np.ndarray, np.ndarray], np.ndarray] | None = None,
             ) -> SimulationResult:
    """Run one simulation, with policies[j] applied to product j.

    limit_orders(requested, closing_stock), if given, returns the orders actually placed.
    """
    raise NotImplementedError("simulate")
