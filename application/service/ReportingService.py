from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from typing import List

from application.service.AccessPolicy import AccessPolicy
from application.service.ReportQuery import ReportQuery
from application.service.ReportResult import ReportResult
from domain.errors import RuleViolation
from domain.statuses import CaseStatus, OrderStatus, ProductKind, StaffRole
from infrastructure.OrderRepository import OrderRepository
from infrastructure.PaymentRepository import PaymentRepository
from infrastructure.ProductRepository import ProductRepository
from infrastructure.ReportExporter import ReportExporter
from infrastructure.ShopRepository import ShopRepository
from infrastructure.SupportCaseRepository import SupportCaseRepository


class ReportingService:
    """Read-only summaries. Completed sales and verified payments stay separate (BR16, BR17)."""

    def __init__(self, orders: OrderRepository, payments: PaymentRepository, products: ProductRepository,
                 shops: ShopRepository, cases: SupportCaseRepository, exporter: ReportExporter,
                 policy: AccessPolicy, exportFolder: str) -> None:
        self._orders = orders
        self._payments = payments
        self._products = products
        self._shops = shops
        self._cases = cases
        self._exporter = exporter
        self._policy = policy
        self._exportFolder = exportFolder

    def buildReport(self, staffId: int, query: ReportQuery) -> ReportResult:
        self._policy.staffMember(staffId, StaffRole.MANAGER)
        return self._build(query)

    def buildShopReport(self, sellerId: int, query: ReportQuery) -> ReportResult:
        """The same measures, limited to the seller's own shop."""
        return self._build(replace(query, shopId=self._policy.shopOf(sellerId).shopId))

    def exportReport(self, staffId: int, query: ReportQuery) -> str:
        """Write the report with its filters and definitions, and return the file path."""
        result = self.buildReport(staffId, query)
        values: List[str] = []

        def row(section: str, item: str, value: object, note: str = "") -> None:
            if isinstance(value, float):
                value = f"{value:.0f}"
            values.extend([section, item, str(value), note])

        shop = self._shops.findById(query.shopId) if query.shopId else None
        row("Filter", "Period", f"{query.fromDate} to {query.toDate}", "Inclusive days, UTC")
        row("Filter", "Shop", shop.shopName if shop else "All shops")
        row("Filter", "Product kind", query.productKind or "All kinds")
        for name in ("orderCount", "completedSales", "appliedPaymentTotal", "unappliedVerifiedTotal", "openCases"):
            row("Measure", name, getattr(result, name), ReportResult.DEFINITIONS[name])
        for status, count in result.ordersByStatus.items():
            row("Orders by status", status, count)
        for name, amount in result.salesByShop.items():
            row("Completed sales by shop", name, amount)
        for name, amount in result.salesByKind.items():
            row("Completed sales by kind", name, amount)
        for payment in result.payments:
            row("Verified payment", payment.providerReference, payment.amount,
                f"{payment.status}, {'applied' if payment.isApplied() else 'not applied'}, {payment.updatedAt}")
        for payment in result.pendingPayments:
            row("Pending payment", payment.providerReference, payment.stockReservation.totalMinor,
                f"Requested amount, no final result, {payment.updatedAt}")
        for stock in result.lowAvailability:
            variant = stock.productVariant
            row("Low availability", f"{variant.product.name} / {variant.sku}", stock.availableQuantity(),
                f"Below {query.lowStockThreshold}")
        path = Path(self._exportFolder) / f"report-{query.fromDate}-{query.toDate}-{uuid.uuid4().hex[:8]}.csv"
        return self._exporter.writeCsv(str(path), ["Section", "Item", "Value", "Definition"], values)

    def _build(self, query: ReportQuery) -> ReportResult:
        start, end = self._period(query)
        kind = query.productKind
        result = ReportResult()
        statuses, byShop, byKind = Counter(), defaultdict(float), defaultdict(float)
        for order in self._orders.findInPeriod(start, end):
            lines = [i for i in order.items if kind in (None, i.productVariant.product.productKind)]
            if query.shopId not in (None, order.shop.shopId) or not lines:
                continue
            statuses[order.status] += 1
            result.openCases += sum(c.status in CaseStatus.UNDECIDED for c in self._cases.findByOrder(order.orderId))
            if order.status == OrderStatus.COMPLETED:
                for line in lines:
                    byShop[order.shop.shopName] += line.lineAmount()
                    byKind[line.productVariant.product.productKind] += line.lineAmount()
        result.orderCount = sum(statuses.values())
        result.ordersByStatus, result.salesByShop, result.salesByKind = dict(statuses), dict(byShop), dict(byKind)
        result.completedSales = float(sum(byShop.values()))
        result.pendingPayments = [
            p for p in self._payments.findPendingInPeriod(start, end)
            if query.shopId in (None, p.stockReservation.shop.shopId) and self._hasKind(p.stockReservation, kind)]
        for payment in self._payments.findVerifiedInPeriod(start, end):
            reservation = payment.stockReservation
            if query.shopId not in (None, reservation.shop.shopId) or not self._hasKind(reservation, kind):
                continue
            result.payments.append(payment)
            if payment.isApplied():
                result.appliedPaymentTotal += payment.amount
            else:
                result.unappliedVerifiedTotal += payment.amount
        result.lowAvailability = self._lowAvailability(query)
        return result

    def _hasKind(self, reservation, kind) -> bool:
        return kind is None or any(
            self._products.findVariant(i.variantStock.productVariant.variantId).product.productKind == kind
            for i in reservation.reservationItem)

    def _lowAvailability(self, query: ReportQuery) -> list:
        return [v.variantStock for p in self._products.findSearchable() for v in p.productVariant
                if query.shopId in (None, p.shop.shopId) and query.productKind in (None, p.productKind)
                and v.isActive() and v.variantStock
                and v.variantStock.availableQuantity() < query.lowStockThreshold]

    @staticmethod
    def _period(query: ReportQuery):
        try:
            first, last = date.fromisoformat(query.fromDate), date.fromisoformat(query.toDate)
        except (TypeError, ValueError):
            raise RuleViolation("Choose a valid reporting period.") from None
        if first > last:
            raise RuleViolation("The period ends before it starts.")
        if query.productKind is not None and query.productKind not in ProductKind.ALL:
            raise RuleViolation("Unknown product kind.")
        return first.isoformat(), (last + timedelta(days=1)).isoformat()
