from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from domain.Order import Order
    from domain.ProductFeedback import ProductFeedback
    from domain.ProductVariant import ProductVariant
    from domain.ReservationItem import ReservationItem


@dataclass(eq=False)
class OrderItem:
    orderItemId: Optional[int] = None
    skuSnapshot: Optional[str] = None
    nameSnapshot: Optional[str] = None
    quantity: int = 0
    unitPrice: float = 0.0

    order: Optional[Order] = field(default=None, repr=False)                      # 1
    productVariant: Optional[ProductVariant] = field(default=None, repr=False)    # 1
    reservationItem: Optional[ReservationItem] = field(default=None, repr=False)  # 1
    productFeedback: Optional[ProductFeedback] = field(default=None, repr=False)  # 0..1

    def lineAmount(self) -> float:
        return float(self.quantity * self.unitPrice)
