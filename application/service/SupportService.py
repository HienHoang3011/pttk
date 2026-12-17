from __future__ import annotations

from typing import Any, Callable, Dict, List

from application.service.AccessPolicy import AccessPolicy
from application.service.OrderService import OrderService
from application.service.SupportRequest import SupportRequest
from application.service.timing import utcNow
from domain.ProductFeedback import ProductFeedback
from domain.SupportCase import SupportCase
from domain.errors import NotFound, RuleViolation
from domain.statuses import CaseStatus, OrderStatus, StaffRole
from infrastructure.AuditLog import AuditLog
from infrastructure.Database import Database
from infrastructure.OrderRepository import OrderRepository
from infrastructure.ProductFeedbackRepository import ProductFeedbackRepository
from infrastructure.SupportCaseRepository import SupportCaseRepository


class SupportService:
    """Purchase cases, cancellation decisions and product reviews."""

    REQUEST_EVIDENCE = "RequestEvidence"
    DECISIONS = (REQUEST_EVIDENCE, CaseStatus.RESOLVED, CaseStatus.REJECTED, CaseStatus.CANCELLATION_ACCEPTED)

    def __init__(self, database: Database, cases: SupportCaseRepository, orders: OrderRepository,
                 feedback: ProductFeedbackRepository, orderService: OrderService, policy: AccessPolicy,
                 audit: AuditLog) -> None:
        self._database = database
        self._cases = cases
        self._orders = orders
        self._feedback = feedback
        self._orderService = orderService
        self._policy = policy
        self._audit = audit

    # Reading

    def listCases(self, staffId: int) -> List[SupportCase]:
        self._policy.staffMember(staffId, StaffRole.SUPPORT)
        return self._cases.findAll()

    def viewCase(self, staffId: int, caseId: int) -> SupportCase:
        self._policy.staffMember(staffId, StaffRole.SUPPORT)
        return self._require(caseId)

    def listShopCases(self, sellerId: int) -> List[SupportCase]:
        return self._cases.findForShop(self._policy.shopOf(sellerId).shopId)

    def listCustomerCases(self, customerId: int) -> List[SupportCase]:
        return self._cases.findForCustomer(self._policy.customer(customerId).customerId)

    def history(self, case: SupportCase) -> List[Dict[str, Any]]:
        return self._audit.historyOf("SupportCase", case.supportCaseId)

    def reviewsOf(self, productId: int) -> List[ProductFeedback]:
        return self._feedback.findByProduct(productId)

    # Writing

    def openCase(self, customerId: int, orderId: int, input: SupportRequest) -> SupportCase:
        customer = self._policy.customer(customerId)
        if not (input.reason or "").strip():
            raise RuleViolation("Describe the issue first.")

        def action() -> SupportCase:
            order = self._orders.findById(orderId)
            if order is None or order.customer.customerId != customerId:
                raise NotFound("The order does not exist.")
            status = CaseStatus.OPEN
            if input.cancellation:
                status = CaseStatus.CANCELLATION_REQUESTED
                if order.status != OrderStatus.CONFIRMED:
                    raise RuleViolation("Cancellation is possible only before the seller starts processing.")
                if any(c.status == status for c in self._cases.findByOrder(orderId)):
                    raise RuleViolation("A cancellation request is already waiting for a decision.")
            case = self._cases.save(SupportCase(
                reason=input.reason.strip(), evidenceReference=(input.evidenceReference or "").strip() or None,
                status=status, createdAt=utcNow(), order=order))
            self._log(case, f"Customer, account {customer.account.accountId}", "Open case", None, status)
            return case
        return self._database.transaction(action)

    def addEvidence(self, customerId: int, caseId: int, evidence: str) -> SupportCase:
        """Answer a request for more evidence (UC19, A1)."""
        customer = self._policy.customer(customerId)

        def change(case: SupportCase) -> None:
            if case.order.customer.customerId != customerId:
                raise NotFound("The case does not exist.")
            if case.status not in CaseStatus.UNDECIDED:
                raise RuleViolation("This case already has a decision.")
            if not (evidence or "").strip():
                raise RuleViolation("Write the evidence first.")
            case.evidenceReference = "\n".join(filter(None, [case.evidenceReference, evidence.strip()]))
        return self._change(caseId, change, f"Customer, account {customer.account.accountId}", "Add evidence")

    def respond(self, sellerId: int, caseId: int, response: str) -> SupportCase:
        shop = self._policy.shopOf(sellerId)

        def change(case: SupportCase) -> None:
            if case.order.shop.shopId != shop.shopId:
                raise NotFound("The case does not exist.")
            case.recordSellerResponse(response)
        accountId = self._policy.seller(sellerId).account.accountId
        return self._change(caseId, change, f"Seller, account {accountId}", "Reply to case")

    def decide(self, staffId: int, caseId: int, decision: str, reason: str) -> SupportCase:
        staff = self._policy.staffMember(staffId, StaffRole.SUPPORT)
        if decision not in self.DECISIONS:
            raise RuleViolation("Unknown decision.")
        if not (reason or "").strip():
            raise RuleViolation("Give a reason for this decision.")
        actor = f"Support Staff, account {staff.account.accountId}"

        def change(case: SupportCase) -> None:
            if decision == self.REQUEST_EVIDENCE:
                if case.status not in CaseStatus.UNDECIDED:
                    raise RuleViolation("This case already has a decision.")
                return
            if decision == CaseStatus.CANCELLATION_ACCEPTED:
                if case.status != CaseStatus.CANCELLATION_REQUESTED:
                    raise RuleViolation("The customer did not request a cancellation in this case.")
                order = self._orderService.cancelBeforeProcessing(case.order.orderId)
                self._audit.record(utcNow(), actor, "Cancel order", "Order", order.orderId, OrderStatus.CONFIRMED,
                                   order.status, reason.strip())
                case.order = order
            case.recordDecision(decision, reason)
        name = "Request evidence" if decision == self.REQUEST_EVIDENCE else "Decide case"
        return self._change(caseId, change, actor, name, reason.strip())

    def submitFeedback(self, customerId: int, itemId: int, rating: int, comment: str) -> ProductFeedback:
        self._policy.customer(customerId)
        if isinstance(rating, bool) or not isinstance(rating, int) or not 1 <= rating <= 5:
            raise RuleViolation("Choose a rating from 1 to 5.")

        def action() -> ProductFeedback:
            item = self._orders.findItemById(itemId)
            if item is None or item.order.customer.customerId != customerId:
                raise NotFound("The purchased item does not exist.")
            if item.order.status != OrderStatus.COMPLETED:
                raise RuleViolation("You can review an item after its order is completed.")
            if self._feedback.findByOrderItem(itemId):
                raise RuleViolation("You already reviewed this item.")
            return self._feedback.save(ProductFeedback(rating=rating, comment=(comment or "").strip() or None,
                                                       createdAt=utcNow(), orderItem=item))
        return self._database.transaction(action)

    # Helpers

    def _require(self, caseId: int) -> SupportCase:
        case = self._cases.findById(caseId)
        if case is None:
            raise NotFound("The case does not exist.")
        return case

    def _change(self, caseId: int, change: Callable[[SupportCase], None], actor: str, name: str,
                reason: str = None) -> SupportCase:
        def action() -> SupportCase:
            case = self._require(caseId)
            previous = case.status
            change(case)
            self._cases.save(case)
            self._log(case, actor, name, previous, case.status, reason)
            return case
        return self._database.transaction(action)

    def _log(self, case: SupportCase, actor: str, name: str, previous, new, reason=None) -> None:
        self._audit.record(utcNow(), actor, name, "SupportCase", case.supportCaseId, previous, new, reason)
