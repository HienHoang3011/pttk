from __future__ import annotations

from typing import Any, Dict, List, Optional

from domain.OrderItem import OrderItem
from domain.ProductFeedback import ProductFeedback
from infrastructure.Database import Database


class ProductFeedbackRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    def findByOrderItem(self, itemId: int) -> Optional[ProductFeedback]:
        row = self._database.queryOne("SELECT * FROM ProductFeedback WHERE orderItemId = ?", (itemId,))
        return self._build(row) if row else None

    def findByProduct(self, productId: int) -> List[ProductFeedback]:
        """Published reviews of a listing (FR31)."""
        rows = self._database.query(
            "SELECT f.* FROM ProductFeedback f JOIN OrderItem i USING (orderItemId) "
            "JOIN ProductVariant v USING (variantId) WHERE v.productId = ? ORDER BY f.reviewId DESC", (productId,))
        return [self._build(row) for row in rows]

    def save(self, feedback: ProductFeedback) -> ProductFeedback:
        feedback.reviewId = self._database.store("ProductFeedback", "reviewId", feedback.reviewId, {
            "orderItemId": feedback.orderItem.orderItemId, "rating": feedback.rating,
            "comment": feedback.comment, "createdAt": feedback.createdAt})
        return feedback

    def _build(self, row: Dict[str, Any]) -> ProductFeedback:
        return ProductFeedback(orderItem=OrderItem(orderItemId=row.pop("orderItemId")), **row)
