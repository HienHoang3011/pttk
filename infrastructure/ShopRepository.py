from __future__ import annotations

from typing import Any, Dict, List, Optional

from domain.Seller import Seller
from domain.Shop import Shop
from infrastructure.Database import Database


class ShopRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    def findById(self, shopId: int) -> Optional[Shop]:
        row = self._database.queryOne("SELECT * FROM Shop WHERE shopId = ?", (shopId,))
        return self._build(row) if row else None

    def findBySeller(self, sellerId: int) -> Optional[Shop]:
        row = self._database.queryOne("SELECT * FROM Shop WHERE sellerId = ?", (sellerId,))
        return self._build(row) if row else None

    def findAll(self) -> List[Shop]:
        return [self._build(row) for row in self._database.query("SELECT * FROM Shop ORDER BY shopId")]

    def save(self, shop: Shop) -> Shop:
        shop.shopId = self._database.store("Shop", "shopId", shop.shopId, {
            "sellerId": shop.seller.sellerId, "shopName": shop.shopName, "pickupAddress": shop.pickupAddress,
            "reviewReason": shop.reviewReason, "contactDetail": shop.contactDetail, "status": shop.status,
            "createdAt": shop.createdAt, "saleStatus": shop.saleStatus})
        return shop

    def _build(self, row: Dict[str, Any]) -> Shop:
        seller = self._database.queryOne(
            "SELECT sellerId, businessContactName, contactName, status FROM Seller WHERE sellerId = ?",
            (row.pop("sellerId"),))
        return Shop(**row, seller=Seller(**seller))
