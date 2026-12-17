from __future__ import annotations

from typing import Any, Dict, List, Optional

from domain.Cart import Cart
from domain.Customer import Customer
from domain.ProductVariant import ProductVariant
from domain.ReservationItem import ReservationItem
from domain.StockReservation import StockReservation
from domain.VariantStock import VariantStock
from domain.statuses import ReservationStatus
from infrastructure.Database import Database
from infrastructure.ShopRepository import ShopRepository


class StockReservationRepository:
    """Save the reservation and its items together."""

    def __init__(self, database: Database, shops: ShopRepository) -> None:
        self._database = database
        self._shops = shops

    def findById(self, reservationId: int) -> Optional[StockReservation]:
        row = self._database.queryOne("SELECT * FROM StockReservation WHERE reservationId = ?", (reservationId,))
        return self._build(row) if row else None

    def findByCheckoutRef(self, checkoutRef: str) -> Optional[StockReservation]:
        row = self._database.queryOne("SELECT * FROM StockReservation WHERE checkoutRef = ?", (checkoutRef,))
        return self._build(row) if row else None

    def findForCustomer(self, customerId: int) -> List[StockReservation]:
        """Newest first."""
        rows = self._database.query("SELECT * FROM StockReservation WHERE customerId = ? "
                                    "ORDER BY reservationId DESC", (customerId,))
        return [self._build(row) for row in rows]

    def findExpired(self, at: str) -> List[StockReservation]:
        """Holds that passed their deadline and still keep stock."""
        rows = self._database.query("SELECT * FROM StockReservation WHERE status = ? AND expriresAt <= ?",
                                    (ReservationStatus.ACTIVE, at))
        return [self._build(row) for row in rows]

    def save(self, reservation: StockReservation) -> StockReservation:
        reservation.reservationId = self._database.store(
            "StockReservation", "reservationId", reservation.reservationId, {
                "cartId": reservation.cart.cartId, "customerId": reservation.customer.customerId,
                "shopId": reservation.shop.shopId, "checkoutRef": reservation.checkoutRef,
                "totalMinor": reservation.totalMinor, "currency": reservation.currency,
                "status": reservation.status, "createdAt": reservation.createdAt,
                "expriresAt": reservation.expriresAt})
        for item in reservation.reservationItem:
            if item.reservationItemId is None:  # accepted lines never change
                item.reservationItemId = self._database.store("ReservationItem", "reservationItemId", None, {
                    "reservationId": reservation.reservationId, "stockId": item.variantStock.stockId,
                    "quantity": item.quantity, "unitPrice": item.unitPrice, "skuSnapshot": item.skuSnapshot,
                    "nameSnapshot": item.nameSnapshot, "optionSnapshot": item.optionSnapshot})
        return reservation

    def _build(self, row: Dict[str, Any]) -> StockReservation:
        row = dict(row)
        reservation = StockReservation(cart=Cart(cartId=row.pop("cartId")),
                                       customer=Customer(customerId=row.pop("customerId")),
                                       shop=self._shops.findById(row.pop("shopId")), **row)
        lines = self._database.query(
            "SELECT i.*, s.variantId, s.saleableQty, s.heldQty, s.committedQty, s.updateAt "
            "FROM ReservationItem i JOIN VariantStock s USING (stockId) "
            "WHERE i.reservationId = ? ORDER BY i.reservationItemId", (reservation.reservationId,))
        for line in lines:
            stock = VariantStock(stockId=line["stockId"], saleableQty=line["saleableQty"],
                                 heldQty=line["heldQty"], committedQty=line["committedQty"],
                                 updateAt=line["updateAt"],
                                 productVariant=ProductVariant(variantId=line["variantId"]))
            reservation.reservationItem.append(ReservationItem(
                reservationItemId=line["reservationItemId"], quantity=line["quantity"],
                unitPrice=line["unitPrice"], skuSnapshot=line["skuSnapshot"],
                nameSnapshot=line["nameSnapshot"], optionSnapshot=line["optionSnapshot"],
                stockReservation=reservation, variantStock=stock))
        return reservation
