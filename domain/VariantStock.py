from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Optional

from domain.errors import RuleViolation

if TYPE_CHECKING:
    from domain.ProductVariant import ProductVariant
    from domain.ReservationItem import ReservationItem


@dataclass(eq=False)
class VariantStock:
    """available = saleable - held - committed, and it is never negative (BR04)."""

    stockId: Optional[int] = None
    saleableQty: int = 0
    heldQty: int = 0
    committedQty: int = 0
    updateAt: Optional[str] = None

    productVariant: Optional[ProductVariant] = field(default=None, repr=False)        # 1
    reservationItem: List[ReservationItem] = field(default_factory=list, repr=False)  # 0..*

    def availableQuantity(self) -> int:
        return self.saleableQty - self.heldQty - self.committedQty

    def setSaleableQuantity(self, quantity: int, at: str) -> None:
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 0:
            raise RuleViolation("The saleable quantity must be a whole number of zero or more.")
        allocated = self.heldQty + self.committedQty
        if quantity < allocated:
            raise RuleViolation(f"At least {allocated} units are needed: {self.heldQty} held "
                                f"and {self.committedQty} committed.")
        self.saleableQty, self.updateAt = quantity, at

    def hold(self, quantity: int, at: str) -> None:
        self._requirePositive(quantity)
        if quantity > self.availableQuantity():
            raise RuleViolation(f"Only {self.availableQuantity()} units are available.")
        self.heldQty, self.updateAt = self.heldQty + quantity, at

    def releaseHold(self, quantity: int, at: str) -> None:
        self._require(quantity, self.heldQty, "held")
        self.heldQty, self.updateAt = self.heldQty - quantity, at

    def commitHold(self, quantity: int, at: str) -> None:
        self._require(quantity, self.heldQty, "held")
        self.heldQty -= quantity
        self.committedQty, self.updateAt = self.committedQty + quantity, at

    def releaseCommitment(self, quantity: int, at: str) -> None:
        self._require(quantity, self.committedQty, "committed")
        self.committedQty, self.updateAt = self.committedQty - quantity, at

    def consumeCommitment(self, quantity: int, at: str) -> None:
        self._require(quantity, self.committedQty, "committed")
        self.committedQty -= quantity
        self.saleableQty, self.updateAt = self.saleableQty - quantity, at

    @staticmethod
    def _requirePositive(quantity: int) -> None:
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise RuleViolation("The quantity must be a positive whole number.")

    def _require(self, quantity: int, balance: int, label: str) -> None:
        self._requirePositive(quantity)
        if quantity > balance:
            raise RuleViolation(f"Only {balance} units are {label}.")
