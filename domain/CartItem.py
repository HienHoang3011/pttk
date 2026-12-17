from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

from domain.errors import RuleViolation

if TYPE_CHECKING:
    from domain.Cart import Cart
    from domain.ProductVariant import ProductVariant


@dataclass(eq=False)
class CartItem:
    cartItemId: Optional[int] = None
    quantity: int = 0

    cart: Optional[Cart] = field(default=None, repr=False)                      # 1
    productVariant: Optional[ProductVariant] = field(default=None, repr=False)  # 1

    def changeQuantity(self, quantity: int) -> None:
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise RuleViolation("The quantity must be a positive whole number.")
        self.quantity = quantity

    def lineAmount(self) -> float:
        """Estimate at the current price. Checkout validates the price again."""
        return float(self.quantity * self.productVariant.price)
