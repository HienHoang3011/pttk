from __future__ import annotations

from typing import Any, Dict, List

from application.service.SupportRequest import SupportRequest
from application.service.SupportService import SupportService
from domain.ProductFeedback import ProductFeedback
from domain.SupportCase import SupportCase


class SupportController:
    """The caller identifier comes from the authenticated session."""

    def __init__(self, service: SupportService) -> None:
        self._service = service

    def openCase(self, customerId: int, orderId: int, input: SupportRequest) -> SupportCase:
        return self._service.openCase(customerId, orderId, input)

    def addEvidence(self, customerId: int, caseId: int, evidence: str) -> SupportCase:
        return self._service.addEvidence(customerId, caseId, evidence)

    def respond(self, sellerId: int, caseId: int, response: str) -> SupportCase:
        return self._service.respond(sellerId, caseId, response)

    def decide(self, staffId: int, caseId: int, decision: str, reason: str) -> SupportCase:
        return self._service.decide(staffId, caseId, decision, reason)

    def submitFeedback(self, customerId: int, itemId: int, rating: int, comment: str) -> ProductFeedback:
        return self._service.submitFeedback(customerId, itemId, rating, comment)

    def listCases(self, staffId: int) -> List[SupportCase]:
        return self._service.listCases(staffId)

    def viewCase(self, staffId: int, caseId: int) -> SupportCase:
        return self._service.viewCase(staffId, caseId)

    def listShopCases(self, sellerId: int) -> List[SupportCase]:
        return self._service.listShopCases(sellerId)

    def listCustomerCases(self, customerId: int) -> List[SupportCase]:
        return self._service.listCustomerCases(customerId)

    def history(self, case: SupportCase) -> List[Dict[str, Any]]:
        return self._service.history(case)

    def reviewsOf(self, productId: int) -> List[ProductFeedback]:
        return self._service.reviewsOf(productId)
