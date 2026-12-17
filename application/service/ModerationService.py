from __future__ import annotations

import json
from typing import List

from application.service.AccessPolicy import AccessPolicy
from application.service.CatalogueService import CatalogueService
from application.service.timing import utcNow
from domain.Product import Product
from domain.ProductRevision import ProductRevision
from domain.Shop import Shop
from domain.errors import NotFound, RuleViolation
from domain.statuses import RevisionStatus, StaffRole
from infrastructure.AuditLog import AuditLog
from infrastructure.Database import Database
from infrastructure.ProductRepository import ProductRepository
from infrastructure.ProductRevisionRepository import ProductRevisionRepository
from infrastructure.ShopRepository import ShopRepository


class ModerationService:
    """Administrator decisions on shops and listings (UC18, UC25)."""

    def __init__(self, database: Database, shops: ShopRepository, products: ProductRepository,
                 revisions: ProductRevisionRepository, catalogue: CatalogueService, policy: AccessPolicy,
                 audit: AuditLog) -> None:
        self._database = database
        self._shops = shops
        self._products = products
        self._revisions = revisions
        self._catalogue = catalogue
        self._policy = policy
        self._audit = audit

    def listShops(self, staffId: int) -> List[Shop]:
        self._policy.staffMember(staffId, StaffRole.ADMINISTRATOR)
        return self._shops.findAll()

    def listSubmittedRevisions(self, staffId: int) -> List[ProductRevision]:
        self._policy.staffMember(staffId, StaffRole.ADMINISTRATOR)
        return self._revisions.findSubmitted()

    def reviewShop(self, staffId: int, shopId: int, decision: str, reason: str) -> Shop:
        """decision: Approved, Returned, Rejected or Suspended. Approved also lifts a suspension."""
        staff = self._policy.staffMember(staffId, StaffRole.ADMINISTRATOR)

        def action() -> Shop:
            shop = self._shops.findById(shopId)
            if shop is None:
                raise NotFound("The shop does not exist.")
            previous = f"{shop.status}/{shop.saleStatus}"
            shop.recordReview(decision, reason)
            self._shops.save(shop)
            self._audit.record(utcNow(), self._actor(staff), "Review shop", "Shop", shopId, previous,
                               f"{shop.status}/{shop.saleStatus}", shop.reviewReason)
            return shop
        return self._database.transaction(action)

    def reviewRevision(self, staffId: int, revisionId: int, decision: str, reason: str) -> ProductRevision:
        staff = self._policy.staffMember(staffId, StaffRole.ADMINISTRATOR)

        def action() -> ProductRevision:
            revision = self._revisions.findById(revisionId)
            if revision is None:
                raise NotFound("The revision does not exist.")
            now, product = utcNow(), self._products.findById(revision.product.productId)
            revision.product = product
            revision.recordReview(staff, decision, reason, now)
            if decision == RevisionStatus.APPROVED:
                newest = self._revisions.findByProduct(product.productId)[0]
                if newest.version != revision.version:
                    raise RuleViolation("A newer revision of this listing exists.")
                self._catalogue.validate(revision)
                product.applyApprovedRevision(revision)
                categoryId = json.loads(revision.proposedFacts)["categoryId"]
                product.category = next(c for c in self._products.findCategories() if c.categoryId == categoryId)
                self._products.save(product)
            self._revisions.save(revision)
            self._audit.record(now, self._actor(staff), "Review listing", "ProductRevision", revisionId,
                               RevisionStatus.SUBMITTED, revision.status, revision.reviewReasons)
            return revision
        return self._database.transaction(action)

    def suspendProduct(self, staffId: int, productId: int, reason: str) -> Product:
        """Block new purchases. Confirmed orders keep their snapshots (BR01)."""
        staff = self._policy.staffMember(staffId, StaffRole.ADMINISTRATOR)
        if not (reason or "").strip():
            raise RuleViolation("Give a reason for this decision.")

        def action() -> Product:
            product = self._products.findById(productId)
            if product is None:
                raise NotFound("The listing does not exist.")
            if not product.published:
                raise RuleViolation("The listing is not published.")
            product.published = False
            self._products.save(product)
            self._audit.record(utcNow(), self._actor(staff), "Suspend listing", "Product", productId, "Published",
                               "Suspended", reason.strip())
            return product
        return self._database.transaction(action)

    @staticmethod
    def _actor(staff) -> str:
        return f"Administrator, account {staff.account.accountId}"
