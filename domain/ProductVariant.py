from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Optional

from domain.statuses import SaleStatus

if TYPE_CHECKING:
    from domain.CartItem import CartItem
    from domain.OrderItem import OrderItem
    from domain.Product import Product
    from domain.VariantStock import VariantStock


@dataclass(eq=False)
class ProductVariant:
    """Purchasable option. price is in the smallest unit of the currency."""

    variantId: Optional[int] = None
    sku: Optional[str] = None
    skuKey: Optional[str] = None
    optionValues: str = "{}"
    price: Optional[float] = None
    saleStatus: str = SaleStatus.ACTIVE

    product: Optional[Product] = field(default=None, repr=False)            # 1
    variantStock: Optional[VariantStock] = field(default=None, repr=False)  # 0..1
    cartItem: List[CartItem] = field(default_factory=list, repr=False)      # 0..*
    orderItem: List[OrderItem] = field(default_factory=list, repr=False)    # 0..*

    def isActive(self) -> bool:
        return self.saleStatus == SaleStatus.ACTIVE

    @staticmethod
    def normaliseSku(sku: str) -> str:
        """SKU comparison key, unique within the owning shop (BR02)."""
        return "".join(sku.split()).upper()
