from __future__ import annotations

import math
from collections import Counter
from typing import Dict, List

from application.service.text import tokens
from domain.Product import Product


class KeywordIndex:
    """In-memory BM25 ranking over the approved search documents."""

    K1, B = 1.5, 0.75
    RELATIVE_CUT = 0.25  # drop matches far weaker than the best one, such as one shared adjective

    def __init__(self) -> None:
        self._frequencies: Dict[int, Counter] = {}
        self._idf: Dict[str, float] = {}
        self._averageLength = 1.0

    def build(self, products: List[Product]) -> None:
        # The name counts three times, so a title match outranks a mention in the description.
        frequencies = {p.productId: Counter(tokens(f"{p.name} {p.name} {p.searchDocument()}")) for p in products}
        documents = Counter(term for counts in frequencies.values() for term in counts)
        total = len(frequencies)
        self._idf = {t: math.log(1 + (total - n + 0.5) / (n + 0.5)) for t, n in documents.items()}
        self._averageLength = sum(sum(c.values()) for c in frequencies.values()) / total if total else 1.0
        self._frequencies = frequencies

    def search(self, terms: List[str], limit: int) -> List[int]:
        scores = {}
        for productId, counts in self._frequencies.items():
            length = sum(counts.values()) / self._averageLength
            score = sum(self._idf[t] * counts[t] * (self.K1 + 1) /
                        (counts[t] + self.K1 * (1 - self.B + self.B * length))
                        for t in dict.fromkeys(terms) if counts.get(t))
            if score > 0:
                scores[productId] = score
        weakest = self.RELATIVE_CUT * max(scores.values(), default=0)
        return [i for i in sorted(scores, key=lambda i: (-scores[i], i)) if scores[i] >= weakest][:limit]
