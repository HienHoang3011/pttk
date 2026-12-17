from __future__ import annotations

from application.service.AccessPolicy import AccessPolicy
from application.service.CheckoutOutcome import CheckoutOutcome
from application.service.CheckoutService import CheckoutService
from application.service.timing import utcNow
from domain.Payment import Payment
from domain.StockReservation import StockReservation
from domain.errors import AccessDenied, NotFound, RuleViolation
from domain.statuses import PaymentStatus
from infrastructure.AuditLog import AuditLog
from infrastructure.Database import Database
from infrastructure.PaymentGateway import PaymentGateway
from infrastructure.PaymentRepository import PaymentRepository
from infrastructure.PaymentSession import PaymentSession
from infrastructure.StockReservationRepository import StockReservationRepository
from infrastructure.VerifiedPaymentResult import VerifiedPaymentResult


class PaymentService:
    """Record payment attempts and provider evidence. CheckoutService decides on the order."""

    METHODS = ("Card", "Bank transfer", "E-wallet")

    def __init__(self, database: Database, payments: PaymentRepository, reservations: StockReservationRepository,
                 gateway: PaymentGateway, checkout: CheckoutService, policy: AccessPolicy, audit: AuditLog) -> None:
        self._database = database
        self._payments = payments
        self._reservations = reservations
        self._gateway = gateway
        self._checkout = checkout
        self._policy = policy
        self._audit = audit

    def startPayment(self, customerId: int, checkoutRef: str, method: str) -> PaymentSession:
        self._policy.customer(customerId)
        if method not in self.METHODS:
            raise RuleViolation("Choose a payment method.")
        reservation = self._reservations.findByCheckoutRef(checkoutRef)
        if reservation is None or reservation.customer.customerId != customerId:
            raise NotFound("This checkout does not exist.")
        if not reservation.isActive() or reservation.isExpired(utcNow()):
            raise RuleViolation("The stock hold is no longer active. Please check out again.")
        session = self._gateway.createSession(checkoutRef, reservation.totalMinor, reservation.currency, method)
        self._payments.save(Payment(method=method, providerReference=session.providerReference,
                                    updatedAt=utcNow(), stockReservation=reservation))
        return session

    def handleProviderResult(self, payload: str, signature: str) -> CheckoutOutcome:
        result = self._gateway.verifyResult(payload, signature)
        if result is None:
            raise AccessDenied("The payment result is not authentic.")

        def action() -> bool:
            payment = self._payments.findByProviderReference(result.providerReference)
            if payment is None or payment.stockReservation.checkoutRef != result.checkoutRef:
                # Retained apart from confirmed sales for manual verification (BR15).
                self._audit.record(result.verifiedAt, "Payment Provider", "Unmatched payment result", "Payment",
                                   result.providerReference, None, result.status, payload)
                return False
            if payment.status == PaymentStatus.PENDING and result.status != PaymentStatus.PENDING:
                status = self._status(result, payment.stockReservation)
                payment.recordVerifiedResult(status, result.providerReference, result.amount, result.verifiedAt)
                self._payments.save(payment)
                self._audit.record(result.verifiedAt, "Payment Provider", "Record payment result", "Payment",
                                   payment.paymentId, PaymentStatus.PENDING, status, payload)
            return True
        if not self._database.transaction(action):
            return CheckoutOutcome(checkoutRef=result.checkoutRef, status="Unmatched")
        return self._checkout.confirmCheckout(result)

    @staticmethod
    def _status(result: VerifiedPaymentResult, reservation: StockReservation) -> str:
        if result.status != PaymentStatus.APPROVED:
            return result.status
        if result.currency != reservation.currency:
            return PaymentStatus.CURRENCY_MISMATCH
        if result.amount != reservation.totalMinor:
            return PaymentStatus.AMOUNT_MISMATCH
        return PaymentStatus.APPROVED
