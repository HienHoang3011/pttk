from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

from domain.errors import RuleViolation
from domain.statuses import PaymentStatus

if TYPE_CHECKING:
    from domain.Order import Order
    from domain.StockReservation import StockReservation


@dataclass(eq=False)
class Payment:
    """One payment attempt. amount stays empty until the provider reports it."""

    paymentId: Optional[int] = None
    method: Optional[str] = None
    amount: Optional[float] = None
    status: str = PaymentStatus.PENDING
    providerReference: Optional[str] = None
    updatedAt: Optional[str] = None

    stockReservation: Optional[StockReservation] = field(default=None, repr=False)  # 1
    order: Optional[Order] = field(default=None, repr=False)                        # 0..1

    def recordVerifiedResult(self, status: str, reference: str, amount: float, at: str) -> None:
        if self.status != PaymentStatus.PENDING:
            raise RuleViolation("The result of this payment attempt is already recorded.")
        if self.providerReference and reference != self.providerReference:
            raise RuleViolation("The result belongs to another payment attempt.")
        self.status, self.providerReference = status, reference
        self.amount, self.updatedAt = amount, at

    def isApplied(self) -> bool:
        return self.order is not None

    def linkOrder(self, order: Order) -> None:
        if self.isApplied():
            raise RuleViolation("This payment is already applied to an order.")
        if self.status != PaymentStatus.APPROVED:
            raise RuleViolation("Only an approved payment can be applied to an order.")
        if order.stockReservation is not self.stockReservation:
            raise RuleViolation("The order and the payment come from different checkouts.")
        self.order, order.payments = order, self
