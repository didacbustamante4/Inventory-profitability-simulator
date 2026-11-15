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


def _check_shapes(initial_stock: np.ndarray, demand: np.ndarray,
                  policies: list[ReplenishmentPolicy]) -> None:
    if demand.ndim != 2:
        raise ValueError("demand must be a 2-D (days, products) array")
    days, products = demand.shape
    if days == 0:
        raise ValueError("demand must have at least one day")
    if len(policies) != products:
        raise ValueError(f"expected one policy per product ({products}), got {len(policies)}")
    if initial_stock.shape != (products,):
        raise ValueError(f"expected one initial stock per product ({products}), "
                         f"got shape {initial_stock.shape}")


def simulate(initial_stock: np.ndarray, demand: np.ndarray,
             policies: list[ReplenishmentPolicy]) -> SimulationResult:
    """Run one simulation, with policies[j] applied to product j."""
    initial_stock = np.asarray(initial_stock)
    demand = np.asarray(demand)
    _check_shapes(initial_stock, demand, policies)
    demand = demand.astype(np.int64)
    days, products = demand.shape
    opening, arrivals, sold, lost, closing, orders = (
        np.zeros((days, products), dtype=np.int64) for _ in range(6))
    stock = initial_stock.astype(np.int64)
    incoming = np.zeros(products, dtype=np.int64)
    for day in range(days):
        opening[day] = stock
        arrivals[day] = incoming
        available = stock + incoming
        sold[day] = np.minimum(demand[day], available)
        lost[day] = demand[day] - sold[day]
        stock = available - sold[day]
        closing[day] = stock
        incoming = np.array([policy.order_quantity(int(level))
                             for policy, level in zip(policies, stock)], dtype=np.int64)
        orders[day] = incoming
    return SimulationResult(policies[0].name, opening, arrivals, demand, sold, lost, closing,
                            orders)
