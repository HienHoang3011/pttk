from __future__ import annotations

import math
from typing import List

from domain.Product import Product


class ProductVectorIndex:
    """Cosine nearest-neighbour search over unit vectors.

    Product pictures are indexed in the shared CLIP space, so one index serves text and image
    queries. A candidate must reach minSimilarity and stay within margin of the best match. Without
    these limits every query would return the whole catalogue and no-match could never be reported.
    """

    def __init__(self) -> None:
        self.ids: List[int] = []
        self.matrix: List[List[float]] = []

    def build(self, products: List[Product], vectors: List[List[float]]) -> None:
        self.ids, self.matrix = [p.productId for p in products], [self._unit(v) for v in vectors]

    def nearest(self, vector: List[float], limit: int, minSimilarity: float = -1.0,
                margin: float = 2.0) -> List[int]:
        ranked = self.similarities(vector)
        if not ranked:
            return []
        threshold = max(minSimilarity, ranked[0][0] - margin)
        return list(dict.fromkeys(i for score, i in ranked if score >= threshold))[:limit]

    def similarities(self, vector: List[float]) -> List[tuple]:
        query = self._unit(vector)
        scores = [(sum(a * b for a, b in zip(query, row)), i) for i, row in zip(self.ids, self.matrix)]
        return sorted(scores, key=lambda pair: (-pair[0], pair[1]))

    @staticmethod
    def _unit(vector: List[float]) -> List[float]:
        length = math.sqrt(sum(x * x for x in vector)) or 1.0
        return [x / length for x in vector]
