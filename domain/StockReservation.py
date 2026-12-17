from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Optional

from domain.ReservationItem import ReservationItem
from domain.errors import RuleViolation
from domain.statuses import ReservationStatus

if TYPE_CHECKING:
    from domain.Cart import Cart
    from domain.Customer import Customer
    from domain.Order import Order
    from domain.Payment import Payment
    from domain.ProductVariant import ProductVariant
    from domain.Shop import Shop
    from domain.VariantStock import VariantStock


@dataclass(eq=False)
class StockReservation:
    """Timed hold for one customer and one shop at the accepted total."""

    reservationId: Optional[int] = None
    checkoutRef: Optional[str] = None
    totalMinor: float = 0.0
    currency: Optional[str] = None
    status: str = ReservationStatus.ACTIVE
    createdAt: Optional[str] = None
    expriresAt: Optional[str] = None  # spelled as in the class diagram

    customer: Optional[Customer] = field(default=None, repr=False)                    # 1
    cart: Optional[Cart] = field(default=None, repr=False)                            # 1
    shop: Optional[Shop] = field(default=None, repr=False)                            # 1
    reservationItem: List[ReservationItem] = field(default_factory=list, repr=False)  # 1..*
    payment: List[Payment] = field(default_factory=list, repr=False)                  # 0..*
    order: Optional[Order] = field(default=None, repr=False)                          # 0..1

    def addItem(self, variant: ProductVariant, stock: VariantStock, quantity: int) -> ReservationItem:
        """Freeze the accepted offer of one variant (BR07, BR10)."""
        if variant.product.shop.shopId != self.shop.shopId:
            raise RuleViolation("A checkout contains items from one shop only.")
        if stock.productVariant.variantId != variant.variantId:
            raise RuleViolation("The stock record belongs to another variant.")
        if any(i.variantStock.stockId == stock.stockId for i in self.reservationItem):
            raise RuleViolation("This variant is already part of the checkout.")
        item = ReservationItem(quantity=quantity, unitPrice=variant.price, skuSnapshot=variant.sku,
                               nameSnapshot=variant.product.name, optionSnapshot=variant.optionValues,
                               stockReservation=self, variantStock=stock)
        self.reservationItem.append(item)
        return item

    def calculateTotal(self) -> float:
        return float(sum(i.lineAmount() for i in self.reservationItem))

    def isActive(self) -> bool:
        return self.status == ReservationStatus.ACTIVE

    def isExpired(self, at: str) -> bool:
        """Timestamps are ISO 8601 UTC in one fixed format, so text order is time order."""
        return at >= self.expriresAt

    def markConfirmed(self, at: str) -> None:
        self._requireActive()
        if self.isExpired(at):
            raise RuleViolation("The stock hold has expired.")
        self.status = ReservationStatus.CONFIRMED

    def markExpired(self, at: str) -> None:
        self._requireActive()
        if not self.isExpired(at):
            raise RuleViolation("The stock hold has not reached its deadline.")
        self.status = ReservationStatus.EXPIRED

    def markReleased(self) -> None:
        self._requireActive()
        self.status = ReservationStatus.RELEASED

    def _requireActive(self) -> None:
        if not self.isActive():
            raise RuleViolation(f"The stock hold is already {self.status.lower()}.")
