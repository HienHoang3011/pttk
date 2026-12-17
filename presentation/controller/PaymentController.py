from __future__ import annotations

from application.service.CheckoutOutcome import CheckoutOutcome
from application.service.PaymentService import PaymentService
from infrastructure.PaymentSession import PaymentSession


class PaymentController:
    """The callback forwards the raw payload and signature for verification."""

    def __init__(self, service: PaymentService) -> None:
        self._service = service

    def startPayment(self, customerId: int, checkoutRef: str, method: str) -> PaymentSession:
        return self._service.startPayment(customerId, checkoutRef, method)

    def receiveProviderResult(self, payload: str, signature: str) -> CheckoutOutcome:
        return self._service.handleProviderResult(payload, signature)
