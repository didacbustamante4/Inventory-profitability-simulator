from __future__ import annotations

from abc import ABC, abstractmethod
from numbers import Integral


def _require_integer(name: str, value: object) -> None:
    if not isinstance(value, Integral) or isinstance(value, bool):
        raise ValueError(f"{name} must be an integer")


class ReplenishmentPolicy(ABC):
    """Decides the end-of-day order for one product from its stock level."""

    name: str = "base"

    def __init__(self, threshold: int) -> None:
        _require_integer("threshold", threshold)
        if threshold < 0:
            raise ValueError("threshold must be non-negative")
        self.threshold = threshold

    def needs_order(self, stock: int) -> bool:
        return stock < self.threshold

    @abstractmethod
    def order_quantity(self, stock: int) -> int:
        """Units to order for delivery the next morning."""


class FixedQuantityPolicy(ReplenishmentPolicy):
    """Below the threshold, order a fixed quantity."""

    name = "fixed_quantity"

    def __init__(self, threshold: int, quantity: int) -> None:
        super().__init__(threshold)
        _require_integer("quantity", quantity)
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        self.quantity = quantity

    def order_quantity(self, stock: int) -> int:
        return self.quantity if self.needs_order(stock) else 0


class OrderUpToPolicy(ReplenishmentPolicy):
    """Below the threshold, order up to the target."""

    name = "order_up_to"

    def __init__(self, threshold: int, target: int) -> None:
        super().__init__(threshold)
        _require_integer("target", target)
        if target < threshold:
            raise ValueError("target must be at least the threshold")
        self.target = target

    def order_quantity(self, stock: int) -> int:
        return self.target - stock if self.needs_order(stock) else 0
