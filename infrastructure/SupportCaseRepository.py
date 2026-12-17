from __future__ import annotations

from typing import Any, Dict, List, Optional

from domain.SupportCase import SupportCase
from infrastructure.Database import Database
from infrastructure.OrderRepository import OrderRepository


class SupportCaseRepository:
    def __init__(self, database: Database, orders: OrderRepository) -> None:
        self._database = database
        self._orders = orders

    def findById(self, caseId: int) -> Optional[SupportCase]:
        row = self._database.queryOne("SELECT * FROM SupportCase WHERE supportCaseId = ?", (caseId,))
        return self._build(row) if row else None

    def findByOrder(self, orderId: int) -> List[SupportCase]:
        return self._many("WHERE orderId = ?", orderId)

    def findForShop(self, shopId: int) -> List[SupportCase]:
        return self._many("WHERE orderId IN (SELECT orderId FROM Orders WHERE shopId = ?)", shopId)

    def findForCustomer(self, customerId: int) -> List[SupportCase]:
        return self._many("WHERE orderId IN (SELECT orderId FROM Orders WHERE customerId = ?)", customerId)

    def findAll(self) -> List[SupportCase]:
        return self._many("")

    def save(self, case: SupportCase) -> SupportCase:
        case.supportCaseId = self._database.store("SupportCase", "supportCaseId", case.supportCaseId, {
            "orderId": case.order.orderId, "reason": case.reason, "evidenceReference": case.evidenceReference,
            "sellerResponse": case.sellerResponse, "status": case.status, "decision": case.decision,
            "createdAt": case.createdAt})
        return case

    def _many(self, condition: str, *values: object) -> List[SupportCase]:
        rows = self._database.query(f"SELECT * FROM SupportCase {condition} ORDER BY supportCaseId DESC", values)
        return [self._build(row) for row in rows]

    def _build(self, row: Dict[str, Any]) -> SupportCase:
        return SupportCase(order=self._orders.findById(row.pop("orderId")), **row)
