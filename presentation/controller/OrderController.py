from __future__ import annotations

from typing import Any, Dict, List, Optional

from application.service.OrderService import OrderService
from domain.Order import Order


class OrderController:
    """The caller identifier comes from the authenticated session."""

    def __init__(self, service: OrderService) -> None:
        self._service = service

    def viewOrder(self, customerId: int, orderCode: str) -> Optional[Order]:
        return self._service.viewOrder(customerId, orderCode)

    def listCustomerOrders(self, customerId: int) -> List[Order]:
        return self._service.listCustomerOrders(customerId)

    def listShopOrders(self, sellerId: int, shopId: int) -> List[Order]:
        return self._service.listShopOrders(sellerId, shopId)

    def startProcessing(self, sellerId: int, orderId: int) -> Order:
        return self._service.startProcessing(sellerId, orderId)

    def completeOrder(self, sellerId: int, orderId: int) -> Order:
        return self._service.completeOrder(sellerId, orderId)

    def history(self, order: Order) -> List[Dict[str, Any]]:
        return self._service.history(order)
