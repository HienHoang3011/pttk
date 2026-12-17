from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Optional

from domain.CartItem import CartItem
from domain.errors import NotFound

if TYPE_CHECKING:
    from domain.Customer import Customer
    from domain.ProductVariant import ProductVariant
    from domain.StockReservation import StockReservation


@dataclass(eq=False)
class Cart:
    """Purchase intent grouped by shop. Editing a cart never holds stock (BR06)."""

    cartId: Optional[int] = None
    sessionKey: Optional[str] = None
    isActive: bool = True
    createdAt: Optional[str] = None
    updatedAt: Optional[str] = None

    customer: Optional[Customer] = field(default=None, repr=False)                      # 1
    items: List[CartItem] = field(default_factory=list, repr=False)                     # 0..*
    stockReservation: List[StockReservation] = field(default_factory=list, repr=False)  # 0..*

    def addItem(self, variant: ProductVariant, quantity: int) -> CartItem:
        """Add a variant, or raise the quantity of its existing line."""
        item = self._find(variant.variantId)
        if item is not None:
            item.changeQuantity(item.quantity + quantity if quantity > 0 else quantity)
            return item
        item = CartItem(cart=self, productVariant=variant)
        item.changeQuantity(quantity)
        self.items.append(item)
        return item

    def updateQuantity(self, variantId: int, quantity: int) -> CartItem:
        item = self._require(variantId)
        item.changeQuantity(quantity)
        return item

    def removeItem(self, variantId: int) -> None:
        self.items.remove(self._require(variantId))

    def itemsOfShop(self, shopId: int) -> List[CartItem]:
        return [i for i in self.items if i.productVariant.product.shop.shopId == shopId]

    def shopSubtotal(self, shopId: int) -> float:
        return float(sum(i.lineAmount() for i in self.itemsOfShop(shopId)))

    def removePurchasedQuantity(self, variantId: int, quantity: int) -> None:
        """Subtract only the purchased units. Units added later stay in the cart."""
        item = self._find(variantId)
        if item is None:
            return
        if item.quantity > quantity:
            item.changeQuantity(item.quantity - quantity)
        else:
            self.items.remove(item)

    def _find(self, variantId: int) -> Optional[CartItem]:
        return next((i for i in self.items if i.productVariant.variantId == variantId), None)

    def _require(self, variantId: int) -> CartItem:
        item = self._find(variantId)
        if item is None:
            raise NotFound("This item is not in the cart.")
        return item
