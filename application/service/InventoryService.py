from __future__ import annotations

from typing import List, Optional

from application.service.AccessPolicy import AccessPolicy
from application.service.timing import utcNow
from domain.VariantStock import VariantStock
from domain.errors import NotFound, RuleViolation
from infrastructure.AuditLog import AuditLog
from infrastructure.Database import Database
from infrastructure.ProductRepository import ProductRepository
from infrastructure.VariantStockRepository import VariantStockRepository


class InventoryService:
    """Saleable quantities of the seller's own variants, with one rule for all four kinds."""

    def __init__(self, database: Database, products: ProductRepository, stocks: VariantStockRepository,
                 policy: AccessPolicy, audit: AuditLog) -> None:
        self._database = database
        self._products = products
        self._stocks = stocks
        self._policy = policy
        self._audit = audit

    def listStock(self, sellerId: int, threshold: Optional[int] = None) -> List[VariantStock]:
        """Stock levels of the shop, or only those below the threshold (FR15, FR18)."""
        shop = self._policy.shopOf(sellerId)
        levels = []
        for product in self._products.findByShop(shop.shopId):
            for variant in product.productVariant:
                stock = variant.variantStock or VariantStock(productVariant=variant)
                if threshold is None or stock.availableQuantity() < threshold:
                    levels.append(stock)
        return levels

    def updateStock(self, sellerId: int, variantId: int, saleableQty: int, reason: str) -> VariantStock:
        shop = self._policy.shopOf(sellerId)
        if not (reason or "").strip():
            raise RuleViolation("Give a reason for the stock change.")

        def action() -> VariantStock:
            now = utcNow()
            variant = self._products.findVariant(variantId)
            if variant is None or variant.product.shop.shopId != shop.shopId:
                raise NotFound("This option does not exist in your shop.")
            stock = self._stocks.findByVariantId(variantId) or VariantStock(productVariant=variant)
            previous = stock.saleableQty
            stock.setSaleableQuantity(saleableQty, now)
            self._stocks.save(stock)
            accountId = self._policy.seller(sellerId).account.accountId
            self._audit.record(now, f"Seller, account {accountId}", "Update stock quantity", "VariantStock",
                               variantId, str(previous), str(saleableQty), reason.strip())
            return stock
        return self._database.transaction(action)

    def movements(self, sellerId: int, variantId: int) -> list:
        shop = self._policy.shopOf(sellerId)
        variant = self._products.findVariant(variantId)
        if variant is None or variant.product.shop.shopId != shop.shopId:
            raise NotFound("This option does not exist in your shop.")
        return self._audit.historyOf("VariantStock", variantId)
