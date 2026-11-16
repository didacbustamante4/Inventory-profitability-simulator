import numpy as np

from inventory_sim.policies import ReplenishmentPolicy


class SimulationResult:
    """Daily values per product, each array shaped (days, products)."""

    def __init__(self, opening_stock: np.ndarray, arrivals: np.ndarray, demand: np.ndarray,
                 units_sold: np.ndarray, lost_sales: np.ndarray, closing_stock: np.ndarray,
                 order_quantity: np.ndarray) -> None:
        self.opening_stock = opening_stock
        self.arrivals = arrivals
        self.demand = demand
        self.units_sold = units_sold
        self.lost_sales = lost_sales
        self.closing_stock = closing_stock
        self.order_quantity = order_quantity


def simulate(initial_stock: np.ndarray, demand: np.ndarray,
             policies: list[ReplenishmentPolicy]) -> SimulationResult:
    """Run one simulation, with policies[j] applied to product j."""
    demand = demand.astype(np.int64)
    days, products = demand.shape
    opening = np.zeros((days, products), dtype=np.int64)
    arrivals = np.zeros((days, products), dtype=np.int64)
    sold = np.zeros((days, products), dtype=np.int64)
    lost = np.zeros((days, products), dtype=np.int64)
    closing = np.zeros((days, products), dtype=np.int64)
    orders = np.zeros((days, products), dtype=np.int64)
    stock = initial_stock.astype(np.int64)
    incoming = np.zeros(products, dtype=np.int64)
    for day in range(days):
        opening[day] = stock
        arrivals[day] = incoming
        available = stock + incoming
        # Sell the demand where there is enough stock, otherwise everything available.
        sold[day] = np.where(demand[day] <= available, demand[day], available)
        lost[day] = demand[day] - sold[day]
        stock = available - sold[day]
        closing[day] = stock
        incoming = np.array([policy.order_quantity(int(level))
                             for policy, level in zip(policies, stock)], dtype=np.int64)
        orders[day] = incoming
    return SimulationResult(opening, arrivals, demand, sold, lost, closing, orders)
