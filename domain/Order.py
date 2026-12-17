from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Optional

from domain.OrderItem import OrderItem
from domain.errors import RuleViolation
from domain.statuses import OrderStatus

if TYPE_CHECKING:
    from domain.Customer import Customer
    from domain.Payment import Payment
    from domain.ReservationItem import ReservationItem
    from domain.Shop import Shop
    from domain.StockReservation import StockReservation
    from domain.SupportCase import SupportCase


@dataclass(eq=False)
class Order:
    """Confirmed purchase. Confirmed -> Processing -> Completed, or
    Confirmed -> Cancelled before the seller starts processing (BR13, BR14)."""

    orderId: Optional[int] = None
    orderCode: Optional[str] = None
    requestReference: Optional[str] = None
    createdAt: Optional[str] = None
    status: str = OrderStatus.CONFIRMED
    total: float = 0.0
    addressSnapshot: Optional[str] = None
    receiverName: Optional[str] = None
    receiverPhone: Optional[str] = None

    customer: Optional[Customer] = field(default=None, repr=False)                  # 1
    shop: Optional[Shop] = field(default=None, repr=False)                          # 1
    stockReservation: Optional[StockReservation] = field(default=None, repr=False)  # 1
    items: List[OrderItem] = field(default_factory=list, repr=False)                # 1..*
    payments: Optional[Payment] = field(default=None, repr=False)                   # 1
    supportCases: List[SupportCase] = field(default_factory=list, repr=False)       # 0..*

    def addItemFromReservation(self, item: ReservationItem) -> OrderItem:
        if item.stockReservation is not self.stockReservation:
            raise RuleViolation("The line belongs to another checkout.")
        if item.orderItem is not None:
            raise RuleViolation("The line is already part of an order.")
        line = OrderItem(skuSnapshot=item.skuSnapshot, nameSnapshot=item.nameSnapshot,
                         quantity=item.quantity, unitPrice=item.unitPrice, order=self,
                         productVariant=item.variantStock.productVariant, reservationItem=item)
        item.orderItem = line
        self.items.append(line)
        return line

    def calculateTotal(self) -> float:
        return float(sum(i.lineAmount() for i in self.items))

    def startProcessing(self) -> None:
        self._move(OrderStatus.CONFIRMED, OrderStatus.PROCESSING)

    def complete(self) -> None:
        self._move(OrderStatus.PROCESSING, OrderStatus.COMPLETED)

    def cancel(self) -> None:
        self._move(OrderStatus.CONFIRMED, OrderStatus.CANCELLED)

    def _move(self, expected: str, target: str) -> None:
        if self.status != expected:
            raise RuleViolation(f"An order that is {self.status.lower()} cannot become "
                                f"{target.lower()}.")
        self.status = target
