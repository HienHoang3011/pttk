from __future__ import annotations

from typing import Any, Dict, List, Optional

from domain.Cart import Cart
from domain.CartItem import CartItem
from domain.Customer import Customer
from domain.ReservationItem import ReservationItem
from infrastructure.Database import Database
from infrastructure.ProductRepository import ProductRepository


class CartRepository:
    def __init__(self, database: Database, products: ProductRepository) -> None:
        self._database = database
        self._products = products

    def findById(self, cartId: int) -> Optional[Cart]:
        row = self._database.queryOne("SELECT * FROM Cart WHERE cartId = ?", (cartId,))
        return self._build(row) if row else None

    def findByCustomer(self, customerId: int) -> Optional[Cart]:
        row = self._database.queryOne("SELECT * FROM Cart WHERE customerId = ?", (customerId,))
        return self._build(row) if row else None

    def save(self, cart: Cart) -> Cart:
        cart.cartId = self._database.store("Cart", "cartId", cart.cartId, {
            "customerId": cart.customer.customerId, "sessionKey": cart.sessionKey,
            "isActive": int(cart.isActive), "createdAt": cart.createdAt, "updatedAt": cart.updatedAt})
        for item in cart.items:
            item.cartItemId = self._database.store("CartItem", "cartItemId", item.cartItemId, {
                "cartId": cart.cartId, "variantId": item.productVariant.variantId, "quantity": item.quantity})
        kept = [item.cartItemId for item in cart.items]
        self._database.execute(
            f"DELETE FROM CartItem WHERE cartId = ? AND cartItemId NOT IN ({Database.marks(kept)})",
            [cart.cartId] + kept)
        return cart

    def removePurchasedItems(self, cartId: int, items: List[ReservationItem]) -> Cart:
        """Remove only the purchased units and leave other shop groups in place (BR06)."""
        cart = self.findById(cartId)
        for item in items:
            cart.removePurchasedQuantity(item.variantStock.productVariant.variantId, item.quantity)
        return self.save(cart)

    def _build(self, row: Dict[str, Any]) -> Cart:
        customer = Customer(customerId=row.pop("customerId"))
        row["isActive"] = bool(row["isActive"])
        cart = Cart(**row, customer=customer)
        for line in self._database.query("SELECT * FROM CartItem WHERE cartId = ? ORDER BY cartItemId",
                                         (cart.cartId,)):
            cart.items.append(CartItem(cartItemId=line["cartItemId"], quantity=line["quantity"], cart=cart,
                                       productVariant=self._products.findVariant(line["variantId"])))
        return cart
