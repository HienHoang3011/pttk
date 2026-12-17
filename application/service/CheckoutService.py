from __future__ import annotations

import hashlib
import uuid
from typing import List, Optional

from application.service.AccessPolicy import AccessPolicy
from application.service.CheckoutOutcome import CheckoutOutcome
from application.service.CheckoutRequest import CheckoutRequest
from application.service.timing import shift, utcNow
from domain.Cart import Cart
from domain.CartItem import CartItem
from domain.Order import Order
from domain.Payment import Payment
from domain.StockReservation import StockReservation
from domain.errors import NotFound, RuleViolation
from domain.statuses import PaymentStatus, ReservationStatus
from infrastructure.AuditLog import AuditLog
from infrastructure.CartRepository import CartRepository
from infrastructure.CheckoutContextStore import CheckoutContextStore
from infrastructure.Database import Database
from infrastructure.OrderRepository import OrderRepository
from infrastructure.PaymentRepository import PaymentRepository
from infrastructure.ProductRepository import ProductRepository
from infrastructure.StockReservationRepository import StockReservationRepository
from infrastructure.VariantStockRepository import VariantStockRepository
from infrastructure.VerifiedPaymentResult import VerifiedPaymentResult


class CheckoutService:
    """Hold the stock of one shop group, then turn a paid hold into exactly one order.

    The hold and the confirmation are two separate local transactions. The provider is called
    between them, never inside them.
    """

    def __init__(self, database: Database, carts: CartRepository, products: ProductRepository,
                 stocks: VariantStockRepository, reservations: StockReservationRepository,
                 payments: PaymentRepository, orders: OrderRepository, contexts: CheckoutContextStore,
                 policy: AccessPolicy, audit: AuditLog, holdMinutes: float = 15, currency: str = "VND") -> None:
        self._database = database
        self._carts = carts
        self._products = products
        self._stocks = stocks
        self._reservations = reservations
        self._payments = payments
        self._orders = orders
        self._contexts = contexts
        self._policy = policy
        self._audit = audit
        self._holdMinutes = holdMinutes
        self._currency = currency

    def beginCheckout(self, customerId: int, request: CheckoutRequest) -> StockReservation:
        customer = self._policy.customer(customerId)
        self._validateRequest(request)
        checkoutRef = self._checkoutRef(customerId, request.requestReference)
        existing = self._reservations.findByCheckoutRef(checkoutRef)
        if existing is None:
            self._selectedItems(customerId, request)  # reject a bad selection before staging it
        self._contexts.stage(checkoutRef, request)

        def action() -> StockReservation:
            now = utcNow()
            for expired in self._reservations.findExpired(now):
                self.releaseExpiredHold(expired.reservationId, now)
            repeated = self._reservations.findByCheckoutRef(checkoutRef)
            if repeated is not None:
                return repeated
            items = self._selectedItems(customerId, request)
            variantIds = [i.productVariant.variantId for i in items]
            stocks = {s.productVariant.variantId: s for s in self._stocks.findByVariantIds(variantIds)}
            self._requireSaleable(items, stocks)
            reservation = StockReservation(
                checkoutRef=checkoutRef, currency=self._currency, createdAt=now,
                expriresAt=shift(now, minutes=self._holdMinutes), customer=customer,
                cart=Cart(cartId=request.cartId), shop=items[0].productVariant.product.shop)
            for item in items:
                stock = stocks[item.productVariant.variantId]
                reservation.addItem(item.productVariant, stock, item.quantity)
                stock.hold(item.quantity, now)
                self._stocks.save(stock)
            reservation.totalMinor = reservation.calculateTotal()
            if reservation.totalMinor != request.expectedTotal:
                raise RuleViolation(f"The total changed to {reservation.totalMinor:,.0f} {self._currency}. "
                                    "Please review your cart and confirm again.")
            return self._reservations.save(reservation)
        return self._database.transaction(action)

    def getCheckout(self, customerId: int, checkoutRef: str) -> CheckoutOutcome:
        self._policy.customer(customerId)
        reservation = self._reservations.findByCheckoutRef(checkoutRef)
        if reservation is None or reservation.customer.customerId != customerId:
            raise NotFound("This checkout does not exist.")
        if reservation.isActive() and reservation.isExpired(utcNow()):
            self.releaseExpiredHold(reservation.reservationId, utcNow())
            reservation = self._reservations.findByCheckoutRef(checkoutRef)
        return self._outcome(reservation)

    def listUnfinished(self, customerId: int) -> List[CheckoutOutcome]:
        """Checkouts without an order that are still active or received a payment result (FR12, FR26)."""
        self._policy.customer(customerId)
        outcomes = [self._outcome(r) for r in self._reservations.findForCustomer(customerId)
                    if r.status != ReservationStatus.CONFIRMED]
        return [o for o in outcomes if o.status == ReservationStatus.ACTIVE or o.payment is not None][:20]

    def confirmCheckout(self, result: VerifiedPaymentResult) -> CheckoutOutcome:
        """Apply a recorded provider result. Repeating it returns the stored outcome."""
        accepted = self._contexts.findAccepted(result.checkoutRef)

        def action() -> CheckoutOutcome:
            now = utcNow()
            reservation = self._reservations.findByCheckoutRef(result.checkoutRef)
            payment = self._payments.findByProviderReference(result.providerReference)
            if reservation is None or payment is None \
                    or payment.stockReservation.reservationId != reservation.reservationId:
                raise NotFound("The payment does not belong to a known checkout.")
            if reservation.isActive():
                if reservation.isExpired(now):
                    self.releaseExpiredHold(reservation.reservationId, now)
                elif self._qualifies(payment, result, reservation):
                    self._confirm(reservation, payment, accepted, now)
                elif payment.status == PaymentStatus.DECLINED:
                    self._releaseHold(reservation, now)
                    reservation.markReleased()
                    self._reservations.save(reservation)
            return self._outcome(self._reservations.findByCheckoutRef(result.checkoutRef), payment)
        return self._database.transaction(action)

    def releaseExpiredHold(self, reservationId: int, at: str) -> bool:
        """Return True only for the call that actually released the hold (BR09)."""
        def action() -> bool:
            reservation = self._reservations.findById(reservationId)
            if reservation is None or not reservation.isActive() or not reservation.isExpired(at):
                return False
            self._releaseHold(reservation, at)
            reservation.markExpired(at)
            self._reservations.save(reservation)
            return True
        return self._database.transaction(action)

    # Confirmation

    @staticmethod
    def _qualifies(payment: Payment, result: VerifiedPaymentResult, reservation: StockReservation) -> bool:
        return (payment.status == PaymentStatus.APPROVED and not payment.isApplied()
                and payment.amount == reservation.totalMinor and result.currency == reservation.currency)

    def _confirm(self, reservation: StockReservation, payment: Payment,
                 accepted: CheckoutRequest, now: str) -> None:
        order = Order(orderCode=f"NF-{now[2:10].replace('-', '')}-{uuid.uuid4().hex[:6].upper()}",
                      requestReference=accepted.requestReference, createdAt=now,
                      addressSnapshot=accepted.address, receiverName=accepted.receiverName,
                      receiverPhone=accepted.receiverPhone, customer=reservation.customer,
                      shop=reservation.shop, stockReservation=reservation)
        for item in reservation.reservationItem:
            order.addItemFromReservation(item)
            item.variantStock.commitHold(item.quantity, now)
            self._stocks.save(item.variantStock)
        order.total = order.calculateTotal()
        reservation.markConfirmed(now)
        self._orders.save(order)
        payment.stockReservation = reservation
        payment.linkOrder(order)
        self._payments.save(payment)
        self._reservations.save(reservation)
        self._carts.removePurchasedItems(reservation.cart.cartId, reservation.reservationItem)
        self._audit.record(now, "Marketplace System", "Confirm order", "Order", order.orderId, None, order.status,
                           f"Payment {payment.providerReference} verified")

    def _releaseHold(self, reservation: StockReservation, now: str) -> None:
        for item in reservation.reservationItem:
            item.variantStock.releaseHold(item.quantity, now)
            self._stocks.save(item.variantStock)

    def _outcome(self, reservation: StockReservation, payment: Optional[Payment] = None) -> CheckoutOutcome:
        order = self._orders.findByReservationId(reservation.reservationId)
        attempts = self._payments.findByReservationId(reservation.reservationId)
        latest = attempts[-1] if attempts else None
        return CheckoutOutcome(checkoutRef=reservation.checkoutRef, status=reservation.status, order=order,
                               payment=order.payments if order else payment or latest, reservation=reservation)

    # Validation

    @staticmethod
    def _checkoutRef(customerId: int, requestReference: str) -> str:
        """The same request of the same customer always maps to the same reference."""
        digest = hashlib.sha256(f"{customerId}:{requestReference}".encode()).hexdigest()
        return "CHK-" + digest[:20].upper()

    @staticmethod
    def _validateRequest(request: CheckoutRequest) -> None:
        if not (request.requestReference or "").strip():
            raise RuleViolation("The checkout request needs a reference.")
        for value, label in ((request.receiverName, "recipient name"), (request.receiverPhone, "phone number"),
                             (request.address, "delivery address")):
            if not (value or "").strip():
                raise RuleViolation(f"Enter the {label}.")

    def _selectedItems(self, customerId: int, request: CheckoutRequest) -> List[CartItem]:
        cart = self._carts.findById(request.cartId)
        if cart is None or cart.customer.customerId != customerId:
            raise NotFound("The cart does not exist.")
        items = cart.itemsOfShop(request.shopId)
        if not items:
            raise RuleViolation("The cart has no items from this shop.")
        return items

    @staticmethod
    def _requireSaleable(items: List[CartItem], stocks: dict) -> None:
        problems = []
        for item in items:
            variant, name = item.productVariant, item.productVariant.product.name
            stock = stocks.get(variant.variantId)
            free = stock.availableQuantity() if stock else 0
            if not variant.isActive() or not variant.product.isSearchable():
                problems.append(f"{name} is no longer for sale.")
            elif item.quantity > free:
                problems.append(f"Only {free} units of {name} are available.")
        if problems:
            raise RuleViolation(" ".join(problems))
