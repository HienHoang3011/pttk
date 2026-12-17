from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Optional

from domain.statuses import AccountStatus

if TYPE_CHECKING:
    from domain.Account import Account
    from domain.ProductRevision import ProductRevision


@dataclass(eq=False)
class StaffAccount:
    """Platform role: Administrator, Support Staff or Manager."""

    staffAccountId: Optional[int] = None
    roleName: Optional[str] = None
    status: str = AccountStatus.ACTIVE

    account: Optional[Account] = field(default=None, repr=False)                      # 1
    productRevision: List[ProductRevision] = field(default_factory=list, repr=False)  # 0..*
