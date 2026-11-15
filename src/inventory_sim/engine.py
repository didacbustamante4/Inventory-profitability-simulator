from dataclasses import dataclass

import numpy as np

from inventory_sim.policies import ReplenishmentPolicy


@dataclass
class SimulationResult:
    """Daily values per product, each array shaped (days, products).

    opening_stock is the stock before the morning arrival, so closing_stock equals
    opening_stock + arrivals - units_sold. order_quantity[d] is placed at the end of day d and
    arrives the next morning, so the last row is still outstanding when the run ends.
    """

    policy_name: str
    opening_stock: np.ndarray
    arrivals: np.ndarray
    demand: np.ndarray
    units_sold: np.ndarray
    lost_sales: np.ndarray
    closing_stock: np.ndarray
    order_quantity: np.ndarray

    @property
    def outstanding_order_units(self) -> np.ndarray:
        """Units ordered on the final day, which have not arrived when the run ends."""
        return self.order_quantity[-1]


def simulate(initial_stock: np.ndarray, demand: np.ndarray,
             policies: list[ReplenishmentPolicy]) -> SimulationResult:
    """Run one simulation, with policies[j] applied to product j."""
    raise NotImplementedError("simulate")
