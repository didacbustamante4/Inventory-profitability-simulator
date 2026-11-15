from abc import ABC, abstractmethod
from numbers import Integral


def _integer(name: str, value: object, minimum: int) -> int:
    """value as a plain int, which is at least minimum."""
    if not isinstance(value, Integral) or isinstance(value, bool):
        raise ValueError(f"{name} must be an integer")
    if value < minimum:
        raise ValueError(f"{name} must be at least {minimum}, got {value}")
    return int(value)


class ReplenishmentPolicy(ABC):
    """Decides the end-of-day order for one product from its stock level."""

    name: str

    def __init__(self, threshold: int) -> None:
        self.threshold = _integer("threshold", threshold, 0)

    def needs_order(self, stock: int) -> bool:
        """Whether the stock is strictly below the threshold."""
        return stock < self.threshold

    @property
    @abstractmethod
    def params(self) -> dict[str, int]:
        """The settings of this policy, for storing with a run."""

    @abstractmethod
    def order_quantity(self, stock: int) -> int:
        """Units to order for delivery the next morning."""


class FixedQuantityPolicy(ReplenishmentPolicy):
    """Below the threshold, order a fixed quantity."""

    name = "fixed_quantity"

    def __init__(self, threshold: int, quantity: int) -> None:
        super().__init__(threshold)
        self.quantity = _integer("quantity", quantity, 1)

    @property
    def params(self) -> dict[str, int]:
        """The threshold and the fixed quantity."""
        return {"threshold": self.threshold, "quantity": self.quantity}

    def order_quantity(self, stock: int) -> int:
        """The fixed quantity when below the threshold, otherwise 0."""
        return self.quantity if self.needs_order(stock) else 0


class OrderUpToPolicy(ReplenishmentPolicy):
    """Below the threshold, order up to the target."""

    name = "order_up_to"

    def __init__(self, threshold: int, target: int) -> None:
        super().__init__(threshold)
        self.target = _integer("target", target, self.threshold)

    @property
    def params(self) -> dict[str, int]:
        """The threshold and the target."""
        return {"threshold": self.threshold, "target": self.target}

    def order_quantity(self, stock: int) -> int:
        """Units to reach the target when below the threshold, otherwise 0."""
        return self.target - stock if self.needs_order(stock) else 0
