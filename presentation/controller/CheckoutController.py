from __future__ import annotations

from typing import List

from application.service.CheckoutOutcome import CheckoutOutcome
from application.service.CheckoutRequest import CheckoutRequest
from application.service.CheckoutService import CheckoutService
from domain.StockReservation import StockReservation


class CheckoutController:
    """customerId comes from the session. One checkout covers one shop."""

    def __init__(self, service: CheckoutService) -> None:
        self._service = service

    def beginCheckout(self, customerId: int, request: CheckoutRequest) -> StockReservation:
        return self._service.beginCheckout(customerId, request)

    def getCheckout(self, customerId: int, checkoutRef: str) -> CheckoutOutcome:
        return self._service.getCheckout(customerId, checkoutRef)

    def listUnfinished(self, customerId: int) -> List[CheckoutOutcome]:
        return self._service.listUnfinished(customerId)
