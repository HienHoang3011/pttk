from __future__ import annotations

from typing import List

from application.service.ModerationService import ModerationService
from domain.Product import Product
from domain.ProductRevision import ProductRevision
from domain.Shop import Shop


class ModerationController:
    """staffId comes from the authenticated session."""

    def __init__(self, service: ModerationService) -> None:
        self._service = service

    def listShops(self, staffId: int) -> List[Shop]:
        return self._service.listShops(staffId)

    def listSubmittedRevisions(self, staffId: int) -> List[ProductRevision]:
        return self._service.listSubmittedRevisions(staffId)

    def reviewShop(self, staffId: int, shopId: int, decision: str, reason: str) -> Shop:
        return self._service.reviewShop(staffId, shopId, decision, reason)

    def reviewRevision(self, staffId: int, revisionId: int, decision: str, reason: str) -> ProductRevision:
        return self._service.reviewRevision(staffId, revisionId, decision, reason)

    def suspendProduct(self, staffId: int, productId: int, reason: str) -> Product:
        return self._service.suspendProduct(staffId, productId, reason)
