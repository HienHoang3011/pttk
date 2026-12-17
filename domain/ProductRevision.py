from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

from domain.errors import RuleViolation
from domain.statuses import RevisionStatus

if TYPE_CHECKING:
    from domain.Product import Product
    from domain.StaffAccount import StaffAccount


@dataclass(eq=False)
class ProductRevision:
    """Proposed listing change. proposedFacts, variantChanges and
    imageReferences hold validated JSON text."""

    revisionId: Optional[int] = None
    version: int = 1
    proposedFacts: str = "{}"
    variantChanges: str = "[]"
    imageReferences: str = "[]"
    status: str = RevisionStatus.DRAFT
    submittedAt: Optional[str] = None
    reviewReasons: Optional[str] = None
    reviewAt: Optional[str] = None

    staffAccount: Optional[StaffAccount] = field(default=None, repr=False)  # 0..1
    product: Optional[Product] = field(default=None, repr=False)            # 1

    def submit(self, at: str) -> None:
        if self.status != RevisionStatus.DRAFT:
            raise RuleViolation("Only a draft can be submitted for moderation.")
        self.status, self.submittedAt = RevisionStatus.SUBMITTED, at

    def recordReview(self, reviewer: StaffAccount, status: str, reasons: str, at: str) -> None:
        if self.status != RevisionStatus.SUBMITTED:
            raise RuleViolation("This revision is no longer waiting for review.")
        if status not in RevisionStatus.DECISIONS:
            raise RuleViolation(f"Unknown listing decision: {status}.")
        reasons = (reasons or "").strip()
        if status != RevisionStatus.APPROVED and not reasons:
            raise RuleViolation("Give a reason for this decision.")
        self.staffAccount, self.status = reviewer, status
        self.reviewReasons, self.reviewAt = reasons or None, at
