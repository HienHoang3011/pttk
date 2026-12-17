from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

from domain.errors import RuleViolation
from domain.statuses import CaseStatus

if TYPE_CHECKING:
    from domain.Order import Order


@dataclass(eq=False)
class SupportCase:
    """Purchase issue or cancellation request. The initial status tells which."""

    supportCaseId: Optional[int] = None
    reason: Optional[str] = None
    evidenceReference: Optional[str] = None
    sellerResponse: Optional[str] = None
    status: str = CaseStatus.OPEN
    decision: Optional[str] = None
    createdAt: Optional[str] = None

    order: Optional[Order] = field(default=None, repr=False)  # 1

    def recordSellerResponse(self, response: str) -> None:
        self._requireUndecided()
        if not (response or "").strip():
            raise RuleViolation("Write a response first.")
        self.sellerResponse = "\n".join(filter(None, [self.sellerResponse, response.strip()]))

    def recordDecision(self, status: str, decision: str) -> None:
        self._requireUndecided()
        if not (decision or "").strip():
            raise RuleViolation("Give a reason for this decision.")
        self.status, self.decision = status, decision.strip()

    def _requireUndecided(self) -> None:
        if self.status not in CaseStatus.UNDECIDED:
            raise RuleViolation("This case already has a decision.")
