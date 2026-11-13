from __future__ import annotations

from abc import ABC, abstractmethod


class ReplenishmentPolicy(ABC):
    """Decides the end-of-day order for one product from its stock level."""

    name: str = "base"

    def __init__(self, threshold: int) -> None:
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
        if target < threshold:
            raise ValueError("target must be at least the threshold")
        self.target = target

    def order_quantity(self, stock: int) -> int:
        return self.target - stock if self.needs_order(stock) else 0
