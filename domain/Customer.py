from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Optional

from domain.statuses import AccountStatus

if TYPE_CHECKING:
    from domain.Account import Account
    from domain.Cart import Cart
    from domain.Order import Order
    from domain.StockReservation import StockReservation


@dataclass(eq=False)
class Customer:
    """Buyer profile linked to exactly one Account."""

    customerId: Optional[int] = None
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    defaultAddress: Optional[str] = None
    status: str = AccountStatus.ACTIVE

    account: Optional[Account] = field(default=None, repr=False)                        # 1
    cart: Optional[Cart] = field(default=None, repr=False)                              # 0..1
    stockReservation: List[StockReservation] = field(default_factory=list, repr=False)  # 0..*
    orders: List[Order] = field(default_factory=list, repr=False)                       # 0..*

    def isActive(self) -> bool:
        return self.status == AccountStatus.ACTIVE
