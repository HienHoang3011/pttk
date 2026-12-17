from __future__ import annotations

from typing import Callable, Optional

from application.service.AccessPolicy import AccessPolicy
from application.service.timing import utcNow
from domain.Cart import Cart
from domain.errors import NotFound, RuleViolation
from infrastructure.CartRepository import CartRepository
from infrastructure.Database import Database
from infrastructure.ProductRepository import ProductRepository


class CartService:
    """Keep one cart per customer. A cart change never holds stock (BR06)."""

    def __init__(self, database: Database, carts: CartRepository, products: ProductRepository,
                 policy: AccessPolicy) -> None:
        self._database = database
        self._carts = carts
        self._products = products
        self._policy = policy

    def getCart(self, customerId: int) -> Cart:
        return self._change(customerId, None)

    def addItem(self, customerId: int, variantId: int, quantity: int) -> Cart:
        def change(cart: Cart) -> None:
            variant = self._products.findVariant(variantId)
            if variant is None:
                raise NotFound("This option does not exist.")
            item = cart.addItem(variant, quantity)
            self._requireAvailable(variant, item.quantity)
        return self._change(customerId, change)

    def updateQuantity(self, customerId: int, variantId: int, quantity: int) -> Cart:
        def change(cart: Cart) -> None:
            before = next((i.quantity for i in cart.items if i.productVariant.variantId == variantId), 0)
            item = cart.updateQuantity(variantId, quantity)
            if quantity > before:  # a decrease is always allowed
                self._requireAvailable(item.productVariant, quantity)
        return self._change(customerId, change)

    def removeItem(self, customerId: int, variantId: int) -> Cart:
        return self._change(customerId, lambda cart: cart.removeItem(variantId))

    def _change(self, customerId: int, change: Optional[Callable[[Cart], None]]) -> Cart:
        def action() -> Cart:
            customer = self._policy.customer(customerId)
            now = utcNow()
            cart = self._carts.findByCustomer(customerId)
            if cart is None:
                cart = self._carts.save(Cart(customer=customer, createdAt=now, updatedAt=now))
            if change is not None:
                change(cart)
                cart.updatedAt = now
                self._carts.save(cart)
            return cart
        return self._database.transaction(action)

    @staticmethod
    def _requireAvailable(variant, quantity: int) -> None:
        if not variant.isActive() or not variant.product.isSearchable():
            raise RuleViolation(f"{variant.product.name} is no longer for sale.")
        free = variant.variantStock.availableQuantity() if variant.variantStock else 0
        if quantity > free:
            raise RuleViolation(f"Only {free} units of {variant.product.name} are available.")
