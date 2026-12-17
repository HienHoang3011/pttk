from __future__ import annotations

from typing import Any, Dict, List, Optional

from application.service.CatalogueService import CatalogueService
from application.service.InventoryService import InventoryService
from domain.Product import Product
from domain.ProductRevision import ProductRevision
from domain.Shop import Shop
from domain.VariantStock import VariantStock


class SellerController:
    """sellerId comes from the authenticated session."""

    def __init__(self, catalogue: CatalogueService, inventory: InventoryService) -> None:
        self._catalogue = catalogue
        self._inventory = inventory

    def findShop(self, sellerId: int) -> Optional[Shop]:
        return self._catalogue.findShop(sellerId)

    def submitShop(self, sellerId: int, shop: Shop) -> Shop:
        return self._catalogue.submitShop(sellerId, shop)

    def listProducts(self, sellerId: int) -> List[Product]:
        return self._catalogue.listProducts(sellerId)

    def saveRevision(self, sellerId: int, revision: ProductRevision) -> ProductRevision:
        return self._catalogue.saveRevision(sellerId, revision)

    def submitRevision(self, sellerId: int, revisionId: int) -> ProductRevision:
        return self._catalogue.submitRevision(sellerId, revisionId)

    def listStock(self, sellerId: int, threshold: Optional[int] = None) -> List[VariantStock]:
        return self._inventory.listStock(sellerId, threshold)

    def updateStock(self, sellerId: int, variantId: int, saleableQty: int, reason: str) -> VariantStock:
        return self._inventory.updateStock(sellerId, variantId, saleableQty, reason)

    def stockMovements(self, sellerId: int, variantId: int) -> List[Dict[str, Any]]:
        return self._inventory.movements(sellerId, variantId)
