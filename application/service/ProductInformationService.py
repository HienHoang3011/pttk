from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from application.service.GuidanceAnswer import GuidanceAnswer
from application.service.QueryUnderstanding import QueryUnderstanding
from application.service.text import tokens
from domain.Product import Product
from domain.ProductVariant import ProductVariant
from domain.errors import NotFound, RuleViolation, ServiceUnavailable
from infrastructure.AnswerComposer import AnswerComposer
from infrastructure.ProductInformationSource import ProductInformationSource
from infrastructure.ProductRepository import ProductRepository


class ProductInformationService:
    """Answer questions about one listing from approved evidence only (FR25, BR18).

    It has no access to orders, payments or customer records and it never writes data.
    """

    LIMIT_TEXT = ("The approved information for this product does not answer that question. "
                  "You can check the listing details above.")

    def __init__(self, products: ProductRepository, source: ProductInformationSource,
                 composer: AnswerComposer, queries: QueryUnderstanding) -> None:
        self._products = products
        self._source = source
        self._composer = composer
        self._queries = queries

    def answer(self, productId: int, question: str, variantId: Optional[int] = None) -> GuidanceAnswer:
        question = (question or "").strip()
        if not question:
            raise RuleViolation("Type a question first.")
        if len(question) > 500:
            raise RuleViolation("Use a shorter question.")
        product = self._approved(productId)
        selected = next((v for v in product.productVariant if v.variantId == variantId and v.isActive()), None)

        terms = " ".join(self._queries.expand(question))
        facts = self._facts(product, selected)
        references = self._source.findReferences(product, terms)
        evidence = references + facts
        try:
            status, text, cited = self._composer.compose(question, product.name, evidence)
        except ServiceUnavailable:
            return self._passages(references, facts, terms)

        sources = [evidence[i] for i in cited]
        current = set(self._source.findReferences(product, terms)) | set(facts)
        if not all(s in current for s in sources):  # a guide changed while composing
            return self._passages(self._source.findReferences(product, terms), facts, terms)
        return GuidanceAnswer(text=text, sourceReferences=self._titles(sources), status=status)

    def listGuides(self, productId: int) -> List[Dict[str, Any]]:
        """Full guides, readable even when the assistant cannot answer."""
        return self._source.findGuides(self._approved(productId))

    def _approved(self, productId: int) -> Product:
        product = self._products.findById(productId)
        if product is None or not product.isSearchable():
            raise NotFound("This product is not available.")
        return product

    def _passages(self, references: List[str], facts: List[str], terms: str) -> GuidanceAnswer:
        """Show the approved passages themselves when no answer could be composed (AFR09)."""
        wanted = set(tokens(terms))
        relevant = [f for f in facts if wanted & set(tokens(self._body(f)))] + references[:2]
        if not relevant:
            return GuidanceAnswer(text=self.LIMIT_TEXT, status="InformationLimit")
        return GuidanceAnswer(text="\n".join(self._body(r) for r in relevant),
                              sourceReferences=self._titles(relevant), status="PassagesOnly")

    @staticmethod
    def _facts(product: Product, selected: Optional[ProductVariant]) -> List[str]:
        version = product.productRevision[0].version if product.productRevision else 1
        title = f"Approved listing (revision {version})"
        options = [ProductInformationService._option(v) for v in product.productVariant if v.isActive()]
        lines = product.specifications() + [f"Description: {product.description}",
                                            f"Available options: {'; '.join(options)}"]
        if selected is not None:
            lines.append(f"Option the customer selected: {ProductInformationService._option(selected)}")
        return [f"{title}: {line}" for line in lines]

    @staticmethod
    def _option(variant: ProductVariant) -> str:
        return ", ".join(f"{k} {v}" for k, v in json.loads(variant.optionValues).items()) or variant.sku

    @staticmethod
    def _body(reference: str) -> str:
        return reference.split("): ", 1)[1]

    @staticmethod
    def _titles(references: List[str]) -> List[str]:
        return list(dict.fromkeys(r.split("): ", 1)[0] + ")" for r in references))
