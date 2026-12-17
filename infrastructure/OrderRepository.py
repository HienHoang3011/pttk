from __future__ import annotations

from typing import Any, Dict, List, Optional

from domain.Customer import Customer
from domain.Order import Order
from domain.OrderItem import OrderItem
from domain.ProductFeedback import ProductFeedback
from infrastructure.Database import Database
from infrastructure.PaymentRepository import PaymentRepository
from infrastructure.ProductRepository import ProductRepository
from infrastructure.StockReservationRepository import StockReservationRepository


class OrderRepository:
    """Persist the Order and its OrderItems together. The calling service checks ownership."""

    def __init__(self, database: Database, reservations: StockReservationRepository,
                 payments: PaymentRepository, products: ProductRepository) -> None:
        self._database = database
        self._reservations = reservations
        self._payments = payments
        self._products = products

    def findById(self, orderId: int) -> Optional[Order]:
        return self._one("orderId = ?", orderId)

    def findItemById(self, itemId: int) -> Optional[OrderItem]:
        row = self._database.queryOne("SELECT orderId FROM OrderItem WHERE orderItemId = ?", (itemId,))
        if row is None:
            return None
        return next(i for i in self.findById(row["orderId"]).items if i.orderItemId == itemId)

    def findByCode(self, orderCode: str) -> Optional[Order]:
        return self._one("orderCode = ?", orderCode)

    def findByReservationId(self, reservationId: int) -> Optional[Order]:
        return self._one("reservationId = ?", reservationId)

    def findByRequestReference(self, requestReference: str) -> Optional[Order]:
        return self._one("requestReference = ?", requestReference)

    def findForShop(self, shopId: int) -> List[Order]:
        return self._many("shopId = ?", shopId)

    def findForCustomer(self, customerId: int) -> List[Order]:
        return self._many("customerId = ?", customerId)

    def findInPeriod(self, fromDate: str, toDate: str) -> List[Order]:
        return self._many("createdAt >= ? AND createdAt < ?", fromDate, toDate)

    def save(self, order: Order) -> Order:
        order.orderId = self._database.store("Orders", "orderId", order.orderId, {
            "reservationId": order.stockReservation.reservationId, "customerId": order.customer.customerId,
            "shopId": order.shop.shopId, "orderCode": order.orderCode,
            "requestReference": order.requestReference, "createdAt": order.createdAt, "status": order.status,
            "total": order.total, "addressSnapshot": order.addressSnapshot,
            "receiverName": order.receiverName, "receiverPhone": order.receiverPhone})
        for item in order.items:
            if item.orderItemId is None:  # agreed lines never change
                item.orderItemId = self._database.store("OrderItem", "orderItemId", None, {
                    "orderId": order.orderId, "variantId": item.productVariant.variantId,
                    "reservationItemId": item.reservationItem.reservationItemId,
                    "skuSnapshot": item.skuSnapshot, "nameSnapshot": item.nameSnapshot,
                    "quantity": item.quantity, "unitPrice": item.unitPrice})
        return order

    def _one(self, condition: str, *values: object) -> Optional[Order]:
        found = self._many(condition, *values)
        return found[0] if found else None

    def _many(self, condition: str, *values: object) -> List[Order]:
        rows = self._database.query(f"SELECT * FROM Orders WHERE {condition} ORDER BY orderId DESC", values)
        return [self._build(row) for row in rows]

    def _build(self, row: Dict[str, Any]) -> Order:
        customer = self._database.queryOne(
            "SELECT customerId, name, email, phone, defaultAddress, status FROM Customer WHERE customerId = ?",
            (row.pop("customerId"),))
        reservation = self._reservations.findById(row.pop("reservationId"))
        row.pop("shopId")
        order = Order(**row, customer=Customer(**customer), shop=reservation.shop, stockReservation=reservation)
        reservation.order = order
        order.payments = self._payments.findAppliedForOrder(order.orderId)
        if order.payments:
            order.payments.order, order.payments.stockReservation = order, reservation
        accepted = {i.reservationItemId: i for i in reservation.reservationItem}
        for line in self._database.query("SELECT * FROM OrderItem WHERE orderId = ? ORDER BY orderItemId",
                                         (order.orderId,)):
            item = OrderItem(orderItemId=line["orderItemId"], skuSnapshot=line["skuSnapshot"],
                             nameSnapshot=line["nameSnapshot"], quantity=line["quantity"],
                             unitPrice=line["unitPrice"], order=order,
                             productVariant=self._products.findVariant(line["variantId"]),
                             reservationItem=accepted[line["reservationItemId"]])
            item.reservationItem.orderItem = item
            review = self._database.queryOne(
                "SELECT reviewId, rating, comment, createdAt FROM ProductFeedback WHERE orderItemId = ?",
                (item.orderItemId,))
            if review:
                item.productFeedback = ProductFeedback(**review, orderItem=item)
            order.items.append(item)
        return order
