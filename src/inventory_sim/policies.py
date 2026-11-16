import numpy as np


def _integer(name: str, value: object, minimum: int) -> int:
    # bool is a subclass of int, so it is excluded explicitly.
    if not isinstance(value, (int, np.integer)) or isinstance(value, bool):
        raise ValueError(f"{name} must be an integer")
    if value < minimum:
        raise ValueError(f"{name} must be at least {minimum}, got {value}")
    return int(value)


class ReplenishmentPolicy:
    """Decides the end-of-day order for one product from its stock level.

    This is the base class: it holds what the policies share. Each subclass sets its own
    name and overrides params and order_quantity.
    """

    name = "policy"

    def __init__(self, threshold: int) -> None:
        self.threshold = _integer("threshold", threshold, 0)

    def needs_order(self, stock: int) -> bool:
        """Whether the stock is strictly below the threshold."""
        return stock < self.threshold

    def params(self) -> dict[str, int]:
        """The settings of this policy, for storing with a run."""
        return {"threshold": self.threshold}

    def order_quantity(self, stock: int) -> int:
        """Units to order for delivery the next morning. The base policy never orders."""
        return 0

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.params()})"


class FixedQuantityPolicy(ReplenishmentPolicy):
    """Below the threshold, order a fixed quantity."""

    name = "fixed_quantity"

    def __init__(self, threshold: int, quantity: int) -> None:
        super().__init__(threshold)
        self.quantity = _integer("quantity", quantity, 1)

    def params(self) -> dict[str, int]:
        """The threshold and the fixed quantity."""
        return {"threshold": self.threshold, "quantity": self.quantity}

    def order_quantity(self, stock: int) -> int:
        """The fixed quantity when below the threshold, otherwise 0."""
        if self.needs_order(stock):
            return self.quantity
        return 0


class OrderUpToPolicy(ReplenishmentPolicy):
    """Below the threshold, order up to the target."""

    name = "order_up_to"

    def __init__(self, threshold: int, target: int) -> None:
        super().__init__(threshold)
        self.target = _integer("target", target, self.threshold)

    def params(self) -> dict[str, int]:
        """The threshold and the target."""
        return {"threshold": self.threshold, "target": self.target}

    def order_quantity(self, stock: int) -> int:
        """Units to reach the target when below the threshold, otherwise 0."""
        if self.needs_order(stock):
            return self.target - stock
        return 0
