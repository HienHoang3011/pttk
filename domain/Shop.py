from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Optional

from domain.errors import RuleViolation
from domain.statuses import SaleStatus, ShopStatus

if TYPE_CHECKING:
    from domain.Order import Order
    from domain.Product import Product
    from domain.Seller import Seller
    from domain.StockReservation import StockReservation


@dataclass(eq=False)
class Shop:
    """status records the application decision, saleStatus controls selling."""

    shopId: Optional[int] = None
    shopName: Optional[str] = None
    pickupAddress: Optional[str] = None
    reviewReason: Optional[str] = None
    contactDetail: Optional[str] = None
    status: str = ShopStatus.SUBMITTED
    createdAt: Optional[str] = None
    saleStatus: str = SaleStatus.INACTIVE

    seller: Optional[Seller] = field(default=None, repr=False)                          # 1
    products: List[Product] = field(default_factory=list, repr=False)                   # 0..*
    stockReservation: List[StockReservation] = field(default_factory=list, repr=False)  # 0..*
    order: List[Order] = field(default_factory=list, repr=False)                        # 0..*

    def canSell(self) -> bool:
        return self.status == ShopStatus.APPROVED and self.saleStatus == SaleStatus.ACTIVE

    def recordReview(self, status: str, reason: str) -> None:
        """Store an administrator decision (BR01).

        Suspended is a sale state: the approval itself stays on record.
        """
        if status == SaleStatus.SUSPENDED:
            if self.status != ShopStatus.APPROVED:
                raise RuleViolation("Only an approved shop can be suspended.")
            self.saleStatus = SaleStatus.SUSPENDED
        elif status == ShopStatus.APPROVED:
            self.status = ShopStatus.APPROVED
            self.saleStatus = SaleStatus.ACTIVE
        elif status in (ShopStatus.RETURNED, ShopStatus.REJECTED):
            if self.status != ShopStatus.SUBMITTED:
                raise RuleViolation("Only a submitted application can be returned or rejected.")
            self.status = status
            self.saleStatus = SaleStatus.INACTIVE
        else:
            raise RuleViolation(f"Unknown shop decision: {status}.")
        if status != ShopStatus.APPROVED and not (reason or "").strip():
            raise RuleViolation("Give a reason for this decision.")
        self.reviewReason = (reason or "").strip() or None
