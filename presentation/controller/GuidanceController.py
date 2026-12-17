from __future__ import annotations

from typing import Any, Dict, List, Optional

from application.service.GuidanceAnswer import GuidanceAnswer
from application.service.ProductInformationService import ProductInformationService


class GuidanceController:
    """Product questions use approved public information only."""

    def __init__(self, service: ProductInformationService) -> None:
        self._service = service

    def askProduct(self, productId: int, question: str, variantId: Optional[int] = None) -> GuidanceAnswer:
        return self._service.answer(productId, question, variantId)

    def listGuides(self, productId: int) -> List[Dict[str, Any]]:
        return self._service.listGuides(productId)
