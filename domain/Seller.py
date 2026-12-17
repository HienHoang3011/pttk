from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

from domain.statuses import AccountStatus

if TYPE_CHECKING:
    from domain.Account import Account
    from domain.Shop import Shop


@dataclass(eq=False)
class Seller:
    """Seller profile. A seller operates at most one shop."""

    sellerId: Optional[int] = None
    businessContactName: Optional[str] = None
    contactName: Optional[str] = None
    status: str = AccountStatus.ACTIVE

    account: Optional[Account] = field(default=None, repr=False)  # 1
    shop: Optional[Shop] = field(default=None, repr=False)        # 0..1
