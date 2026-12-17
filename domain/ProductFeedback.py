from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from domain.OrderItem import OrderItem


@dataclass(eq=False)
class ProductFeedback:
    """One review per purchased line of a completed order."""

    reviewId: Optional[int] = None
    rating: Optional[int] = None
    comment: Optional[str] = None
    createdAt: Optional[str] = None

    orderItem: Optional[OrderItem] = field(default=None, repr=False)  # 1
