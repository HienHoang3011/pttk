from __future__ import annotations

from application.service.CartService import CartService
from domain.Cart import Cart


class CartController:
    """customerId comes from the authenticated session."""

    def __init__(self, service: CartService) -> None:
        self._service = service

    def getCart(self, customerId: int) -> Cart:
        return self._service.getCart(customerId)

    def addItem(self, customerId: int, variantId: int, quantity: int) -> Cart:
        return self._service.addItem(customerId, variantId, quantity)

    def updateQuantity(self, customerId: int, variantId: int, quantity: int) -> Cart:
        return self._service.updateQuantity(customerId, variantId, quantity)

    def removeItem(self, customerId: int, variantId: int) -> Cart:
        return self._service.removeItem(customerId, variantId)
