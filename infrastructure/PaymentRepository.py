from __future__ import annotations

from typing import Any, Dict, List, Optional

from domain.Order import Order
from domain.Payment import Payment
from domain.statuses import PaymentStatus
from infrastructure.Database import Database
from infrastructure.StockReservationRepository import StockReservationRepository


class PaymentRepository:
    def __init__(self, database: Database, reservations: StockReservationRepository) -> None:
        self._database = database
        self._reservations = reservations

    def findByProviderReference(self, reference: str) -> Optional[Payment]:
        return self._one("providerReference = ?", reference)

    def findByReservationId(self, reservationId: int) -> List[Payment]:
        return self._many("reservationId = ?", reservationId)

    def findAppliedForOrder(self, orderId: int) -> Optional[Payment]:
        return self._one("orderId = ?", orderId)

    def findVerifiedInPeriod(self, fromDate: str, toDate: str) -> List[Payment]:
        """Payments the provider confirmed. A currency mismatch is left out of totals."""
        return self._many("status IN (?, ?) AND updatedAt >= ? AND updatedAt < ?",
                          PaymentStatus.APPROVED, PaymentStatus.AMOUNT_MISMATCH, fromDate, toDate)

    def findPendingInPeriod(self, fromDate: str, toDate: str) -> List[Payment]:
        return self._many("status = ? AND updatedAt >= ? AND updatedAt < ?", PaymentStatus.PENDING, fromDate, toDate)

    def save(self, payment: Payment) -> Payment:
        payment.paymentId = self._database.store("Payment", "paymentId", payment.paymentId, {
            "reservationId": payment.stockReservation.reservationId,
            "orderId": payment.order.orderId if payment.order else None, "method": payment.method,
            "amount": payment.amount, "status": payment.status,
            "providerReference": payment.providerReference, "updatedAt": payment.updatedAt})
        return payment

    def _one(self, condition: str, *values: object) -> Optional[Payment]:
        found = self._many(condition, *values)
        return found[0] if found else None

    def _many(self, condition: str, *values: object) -> List[Payment]:
        rows = self._database.query(f"SELECT * FROM Payment WHERE {condition} ORDER BY paymentId", values)
        return [self._build(row) for row in rows]

    def _build(self, row: Dict[str, Any]) -> Payment:
        orderId, reservationId = row.pop("orderId"), row.pop("reservationId")
        return Payment(**row, stockReservation=self._reservations.findById(reservationId),
                       order=Order(orderId=orderId) if orderId else None)
