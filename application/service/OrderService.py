from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from application.service.AccessPolicy import AccessPolicy
from application.service.timing import utcNow
from domain.Order import Order
from domain.errors import NotFound, RuleViolation
from infrastructure.AuditLog import AuditLog
from infrastructure.Database import Database
from infrastructure.OrderRepository import OrderRepository
from infrastructure.VariantStockRepository import VariantStockRepository


class OrderService:
    """Order progress. Each status change and its stock change share one transaction."""

    def __init__(self, database: Database, orders: OrderRepository,
                 stocks: VariantStockRepository, policy: AccessPolicy, audit: AuditLog) -> None:
        self._database = database
        self._orders = orders
        self._stocks = stocks
        self._policy = policy
        self._audit = audit

    def viewOrder(self, customerId: int, orderCode: str) -> Optional[Order]:
        self._policy.customer(customerId)
        order = self._orders.findByCode(orderCode)
        return order if order and order.customer.customerId == customerId else None

    def listCustomerOrders(self, customerId: int) -> List[Order]:
        return self._orders.findForCustomer(self._policy.customer(customerId).customerId)

    def listShopOrders(self, sellerId: int, shopId: int) -> List[Order]:
        if self._policy.shopOf(sellerId).shopId != shopId:
            raise NotFound("The shop does not exist.")
        return self._orders.findForShop(shopId)

    def history(self, order: Order) -> List[Dict[str, Any]]:
        """Recorded transitions of an order the caller was already allowed to read (FR12)."""
        return self._audit.historyOf("Order", order.orderId)

    def startProcessing(self, sellerId: int, orderId: int) -> Order:
        def change(order: Order, now: str) -> None:
            if order.payments is None:
                raise RuleViolation("The order has no applied payment.")
            order.startProcessing()
        return self._sellerChange(sellerId, orderId, "Start processing", change)

    def completeOrder(self, sellerId: int, orderId: int) -> Order:
        def change(order: Order, now: str) -> None:
            order.complete()  # rejects a repeated request before any stock change
            for stock, quantity in self._committed(order):
                stock.consumeCommitment(quantity, now)
                self._stocks.save(stock)
        return self._sellerChange(sellerId, orderId, "Complete order", change)

    def cancelBeforeProcessing(self, orderId: int) -> Order:
        """Called by SupportService inside its transaction, after it checked the authority."""
        def action() -> Order:
            now = utcNow()
            order = self._orders.findById(orderId)
            if order is None:
                raise NotFound("The order does not exist.")
            order.cancel()
            for stock, quantity in self._committed(order):
                stock.releaseCommitment(quantity, now)
                self._stocks.save(stock)
            return self._orders.save(order)
        return self._database.transaction(action)

    def _sellerChange(self, sellerId: int, orderId: int, name: str,
                      change: Callable[[Order, str], None]) -> Order:
        shop = self._policy.shopOf(sellerId)

        def action() -> Order:
            now = utcNow()
            order = self._orders.findById(orderId)
            if order is None or order.shop.shopId != shop.shopId:
                raise NotFound("The order does not exist.")
            previous = order.status
            change(order, now)
            self._orders.save(order)
            accountId = self._policy.seller(sellerId).account.accountId
            self._audit.record(now, f"Seller, account {accountId}", name, "Order", orderId, previous, order.status)
            return order
        return self._database.transaction(action)

    def _committed(self, order: Order):
        quantities = {i.productVariant.variantId: i.quantity for i in order.items}
        for stock in self._stocks.findByVariantIds(list(quantities)):
            yield stock, quantities[stock.productVariant.variantId]
