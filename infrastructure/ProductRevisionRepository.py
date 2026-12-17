from __future__ import annotations

from typing import Any, Dict, List, Optional

from domain.ProductRevision import ProductRevision
from domain.statuses import RevisionStatus
from infrastructure.Database import Database
from infrastructure.ProductRepository import ProductRepository, buildRevision
from infrastructure.StaffAccountRepository import StaffAccountRepository


class ProductRevisionRepository:
    def __init__(self, database: Database, products: ProductRepository, staff: StaffAccountRepository) -> None:
        self._database = database
        self._products = products
        self._staff = staff

    def findById(self, revisionId: int) -> Optional[ProductRevision]:
        row = self._database.queryOne("SELECT * FROM ProductRevision WHERE revisionId = ?", (revisionId,))
        return self._build(row) if row else None

    def findByProduct(self, productId: int) -> List[ProductRevision]:
        rows = self._database.query("SELECT * FROM ProductRevision WHERE productId = ? ORDER BY version DESC",
                                    (productId,))
        return [self._build(row) for row in rows]

    def findSubmitted(self) -> List[ProductRevision]:
        rows = self._database.query("SELECT * FROM ProductRevision WHERE status = ? ORDER BY submittedAt",
                                    (RevisionStatus.SUBMITTED,))
        return [self._build(row) for row in rows]

    def save(self, revision: ProductRevision) -> ProductRevision:
        reviewer = revision.staffAccount
        revision.revisionId = self._database.store("ProductRevision", "revisionId", revision.revisionId, {
            "productId": revision.product.productId,
            "reviewerStaffAccountId": reviewer.staffAccountId if reviewer else None,
            "version": revision.version, "proposedFacts": revision.proposedFacts,
            "variantChanges": revision.variantChanges, "ImageReferences": revision.imageReferences,
            "status": revision.status, "submittedAt": revision.submittedAt,
            "reviewReasons": revision.reviewReasons, "reviewAt": revision.reviewAt})
        return revision

    def _build(self, row: Dict[str, Any]) -> ProductRevision:
        revision = buildRevision(row, self._products.findById(row["productId"]))
        if row["reviewerStaffAccountId"]:
            revision.staffAccount = self._staff.findById(row["reviewerStaffAccountId"])
        return revision
