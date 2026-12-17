from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from application.service.text import tokens
from domain.Product import Product


class ProductInformationSource:
    """Read approved guidance documents. This adapter needs no persistent entity of its own.

    Each guide file carries its title, revision, approval status, scope (product, category or
    kind) and passages. Files are read on each request, so an answer always uses the current one.
    """

    MAX_PASSAGES = 6

    def __init__(self, guideRoot: str) -> None:
        self._guideRoot = Path(guideRoot)

    def findReferences(self, product: Product, question: str) -> List[str]:
        """Passages within scope that share a term with the question, best first.

        Each one is formatted as "Title (revision n): passage".
        """
        terms = set(tokens(question))
        ranked = []
        for guide in self._currentGuides():
            if not self._covers(guide["scope"], product):
                continue
            for passage in guide["passages"]:
                score = len(terms & set(tokens(f"{passage['heading']} {passage['text']}")))
                score += len(terms & set(tokens(passage["heading"])))
                if score:
                    ranked.append((score, f"{guide['title']} (revision {guide['revision']}): {passage['text']}"))
        ranked.sort(key=lambda pair: -pair[0])
        return [text for _, text in ranked[:self.MAX_PASSAGES]]

    def findGuides(self, product: Product) -> List[dict]:
        """The full current guides of the product, its category and its kind (Section 3.5.5)."""
        return [g for g in self._currentGuides() if self._covers(g["scope"], product)]

    def _currentGuides(self) -> List[dict]:
        current: Dict[str, dict] = {}
        for path in sorted(self._guideRoot.glob("*.json")):
            for guide in json.loads(path.read_text(encoding="utf-8")):
                known = current.get(guide["title"])
                if guide["status"] == "Approved" and (known is None or guide["revision"] > known["revision"]):
                    current[guide["title"]] = guide
        return list(current.values())

    @staticmethod
    def _covers(scope: dict, product: Product) -> bool:
        if "productName" in scope:
            return scope["productName"] == product.name
        if "category" in scope:
            return scope["category"] == product.category.slug
        return scope.get("kind") == product.productKind
