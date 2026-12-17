from __future__ import annotations

from typing import List, Optional

from domain.ProductVariant import ProductVariant
from domain.VariantStock import VariantStock
from infrastructure.Database import Database


class VariantStockRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    def findByVariantId(self, variantId: int) -> Optional[VariantStock]:
        found = self.findByVariantIds([variantId])
        return found[0] if found else None

    def findByVariantIds(self, variantIds: List[int]) -> List[VariantStock]:
        if not variantIds:
            return []
        rows = self._database.query(
            f"SELECT s.*, v.sku FROM VariantStock s JOIN ProductVariant v USING (variantId) "
            f"WHERE s.variantId IN ({Database.marks(variantIds)})", variantIds)
        return [VariantStock(stockId=r["stockId"], saleableQty=r["saleableQty"], heldQty=r["heldQty"],
                             committedQty=r["committedQty"], updateAt=r["updateAt"],
                             productVariant=ProductVariant(variantId=r["variantId"], sku=r["sku"]))
                for r in rows]

    def save(self, stock: VariantStock) -> VariantStock:
        stock.stockId = self._database.store("VariantStock", "stockId", stock.stockId, {
            "variantId": stock.productVariant.variantId, "saleableQty": stock.saleableQty,
            "heldQty": stock.heldQty, "committedQty": stock.committedQty, "updateAt": stock.updateAt})
        return stock
