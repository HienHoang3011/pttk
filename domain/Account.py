from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

from domain.statuses import AccountStatus

if TYPE_CHECKING:
    from domain.Customer import Customer
    from domain.Seller import Seller
    from domain.StaffAccount import StaffAccount


@dataclass(eq=False)
class Account:
    """Shared sign-in identity. One account may hold several profiles."""

    accountId: Optional[int] = None
    email: Optional[str] = None
    passwordHash: Optional[str] = field(default=None, repr=False)
    displayName: Optional[str] = None
    phoneNumber: Optional[str] = None
    status: str = AccountStatus.ACTIVE

    staffAccount: Optional[StaffAccount] = field(default=None, repr=False)  # 0..1
    seller: Optional[Seller] = field(default=None, repr=False)              # 0..1
    customer: Optional[Customer] = field(default=None, repr=False)          # 0..1

    def isActive(self) -> bool:
        return self.status == AccountStatus.ACTIVE
