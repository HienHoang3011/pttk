from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from domain.OrderItem import OrderItem
    from domain.StockReservation import StockReservation
    from domain.VariantStock import VariantStock


@dataclass(eq=False)
class ReservationItem:
    """Accepted line. Later catalogue edits leave these snapshots unchanged."""

    reservationItemId: Optional[int] = None
    quantity: int = 0
    unitPrice: float = 0.0
    skuSnapshot: Optional[str] = None
    nameSnapshot: Optional[str] = None
    optionSnapshot: str = "{}"

    stockReservation: Optional[StockReservation] = field(default=None, repr=False)  # 1
    variantStock: Optional[VariantStock] = field(default=None, repr=False)          # 1
    orderItem: Optional[OrderItem] = field(default=None, repr=False)                # 0..1

    def lineAmount(self) -> float:
        return float(self.quantity * self.unitPrice)
