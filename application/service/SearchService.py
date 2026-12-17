from __future__ import annotations

import json
import logging
import re
import sqlite3
from typing import List, Optional

from application.service.ParsedQuery import ParsedQuery
from application.service.QueryUnderstanding import QueryUnderstanding
from application.service.SearchResult import SearchResult
from application.service.text import plain
from domain.BookProduct import BookProduct
from domain.Category import Category
from domain.ElectronicsProduct import ElectronicsProduct
from domain.Product import Product
from domain.ProductVariant import ProductVariant
from domain.errors import RuleViolation, ServiceUnavailable
from domain.statuses import ProductKind
from infrastructure.KeywordIndex import KeywordIndex
from infrastructure.MultimodalEncoder import MultimodalEncoder
from infrastructure.ProductRepository import ProductRepository
from infrastructure.ProductVectorIndex import ProductVectorIndex
from infrastructure.SpeechToTextAdapter import SpeechToTextAdapter
from infrastructure.VariantStockRepository import VariantStockRepository

log = logging.getLogger(__name__)


class SearchService:
    """Retrieve candidates, then read the live catalogue and stock before returning them.

    The indexes only suggest identifiers. Eligibility, price and quantity always come from the
    current records (BR01, BR04, BR18), so a stale index cannot show an ineligible offer.
    """

    LIMIT = 30
    FUSION = 60  # constant of reciprocal rank fusion [11]
    # Lowest similarity and distance from the best match, measured with CLIP ViT-B/32 on the demo
    # catalogue. Text-to-image scores are lower than image-to-image scores by nature.
    TEXT_LIMITS = (0.24, 0.03)
    IMAGE_LIMITS = (0.62, 0.10)

    def __init__(self, products: ProductRepository, stocks: VariantStockRepository,
                 queries: QueryUnderstanding, keywords: KeywordIndex, encoder: MultimodalEncoder,
                 vectors: ProductVectorIndex, speech: SpeechToTextAdapter) -> None:
        self._products = products
        self._stocks = stocks
        self._queries = queries
        self._keywords = keywords
        self._encoder = encoder
        self._vectors = vectors
        self._speech = speech

    def searchText(self, text: str, filters: ParsedQuery) -> SearchResult:
        """Hybrid search. An empty text browses the catalogue with the same filters."""
        text = (text or "").strip()
        if len(text) > 300:
            raise RuleViolation("Use a shorter search text.")
        query = self._queries.parse(text, filters)
        self._validate(query)
        try:
            if not text:
                return self._result(self._eligible(self._products.findSearchable(), query))
            exact, isIdentifier = self._exactMatches(text, query)
            if exact or isIdentifier:
                return self._result(self._eligible(exact, query), SearchResult.NO_EXACT_MATCH)
            keywordIds = self._keywords.search(query.keywords, self.LIMIT)
            semanticIds, fallback = [], False
            try:
                wording = self._queries.describe(text)
                if wording:
                    semanticIds = self._vectors.nearest(self._encoder.encodeText(wording), self.LIMIT, *self.TEXT_LIMITS)
            except ServiceUnavailable:
                fallback = True
            rankedIds = self._fuse(keywordIds, semanticIds)
            result = self._result(self._eligible(self._products.findByIds(rankedIds), query))
            result.keywordFallback = fallback
            return result
        except sqlite3.Error:
            log.exception("The catalogue could not be read")
            return SearchResult(status=SearchResult.UNAVAILABLE)

    def searchImage(self, imageFile: str, filters: ParsedQuery) -> SearchResult:
        """Visually similar offers. They are suggestions, not identifications."""
        self._validate(filters)
        ids = self._vectors.nearest(self._encoder.encodeImage(imageFile), self.LIMIT, *self.IMAGE_LIMITS)
        try:
            return self._result(self._eligible(self._products.findByIds(ids), filters))
        except sqlite3.Error:
            log.exception("The catalogue could not be read")
            return SearchResult(status=SearchResult.UNAVAILABLE)

    def transcribe(self, audioFile: str) -> str:
        """Return editable text. The caller searches only after the customer confirms it."""
        text = self._speech.transcribe(audioFile)
        if not text:
            raise RuleViolation("No speech was recognised. Try again or type your search.")
        return text

    def viewProduct(self, productId: int) -> Optional[Product]:
        product = self._products.findById(productId)
        return product if product and product.isSearchable() else None

    def listCategories(self) -> List[Category]:
        return self._products.findCategories()

    def buildIndex(self) -> None:
        """Refresh all derived entries from the approved catalogue.

        Keyword search is ready first and stays available when the encoders are not.
        """
        products = self._products.findSearchable()
        self._keywords.build(products)
        try:
            self._encoder.fit(products)
            rows, vectors = [], []
            for product in products:
                for reference in json.loads(product.productRevision[0].imageReferences):
                    try:
                        vectors.append(self._encoder.encodeImage(reference))
                        rows.append(product)
                    except ServiceUnavailable:
                        log.warning("Image %s could not be indexed", reference)
            self._vectors.build(rows, vectors)
        except ServiceUnavailable as error:
            log.warning("Semantic and image search are off: %s", error)

    # Candidate handling

    def _exactMatches(self, text: str, query: ParsedQuery):
        """Products whose ISBN, model or (inside one shop) SKU equals the text (AFR01)."""
        code = self._code(text)
        looksLikeIsbn = bool(re.fullmatch(r"\d{9}[\dx]|97[89]\d{10}", code))
        looksLikeModel = (" " not in text and len(code) >= 6 and any(c.isdigit() for c in code)
                          and any(c.isalpha() for c in code) and not re.fullmatch(r"\d+[a-z]{1,3}", code))
        matches = []
        for product in self._products.findSearchable():
            identifiers = []
            if isinstance(product, BookProduct):
                identifiers.append(product.isbn)
            if isinstance(product, ElectronicsProduct):
                identifiers.append(product.model)
            if query.shopId and product.shop.shopId == query.shopId:
                identifiers += [v.sku for v in product.productVariant]
            if any(self._code(i) == code for i in identifiers if i):
                matches.append(product)
        return matches, looksLikeIsbn or looksLikeModel

    @staticmethod
    def _code(text: str) -> str:
        return re.sub(r"[^a-z0-9]", "", plain(text))

    def _fuse(self, *rankings: List[int]) -> List[int]:
        scores = {}
        for ranking in rankings:
            for position, productId in enumerate(ranking):
                scores[productId] = scores.get(productId, 0) + 1 / (self.FUSION + position + 1)
        return sorted(scores, key=lambda i: -scores[i])[:self.LIMIT]

    def _eligible(self, products: List[Product], query: ParsedQuery) -> List[Product]:
        """Apply the filters and the live eligibility rules, and keep the rank order."""
        candidates = [p for p in products if p.isSearchable() and self._matches(p, query)]
        variantIds = [v.variantId for p in candidates for v in p.productVariant]
        stocks = {s.productVariant.variantId: s for s in self._stocks.findByVariantIds(variantIds)}
        result = []
        for product in candidates:
            for variant in product.productVariant:
                variant.variantStock = stocks.get(variant.variantId)
            if any(self._purchasable(v) and self._priceFits(v, query) for v in product.productVariant):
                result.append(product)
        return result

    @staticmethod
    def _purchasable(variant: ProductVariant) -> bool:
        return variant.isActive() and variant.variantStock is not None \
            and variant.variantStock.availableQuantity() > 0

    @staticmethod
    def _priceFits(variant: ProductVariant, query: ParsedQuery) -> bool:
        return (query.minPrice is None or variant.price >= query.minPrice) \
            and (query.maxPrice is None or variant.price <= query.maxPrice)

    @classmethod
    def _matches(cls, product: Product, query: ParsedQuery) -> bool:
        return (query.productKind in (None, product.productKind)
                and query.categoryId in (None, product.category.categoryId)
                and query.shopId in (None, product.shop.shopId)
                and all(cls._kindMatches(product, k, v) for k, v in query.kindFilters.items()))

    @staticmethod
    def _kindMatches(product: Product, key: str, wanted: str) -> bool:
        limit = key[:3] if key[:3] in ("min", "max") and key[3:4].isupper() else None
        attribute = key[3].lower() + key[4:] if limit else key
        actual = getattr(product, attribute, None) if attribute in product.KIND_FIELDS else None
        if actual is None:
            return False
        if limit:
            return actual <= float(wanted) if limit == "max" else actual >= float(wanted)
        if isinstance(actual, bool):
            return actual == (plain(wanted) in ("1", "true", "yes"))
        return plain(wanted) in plain(str(actual))

    @staticmethod
    def _validate(query: ParsedQuery) -> None:
        if query.productKind is not None and query.productKind not in ProductKind.ALL:
            raise RuleViolation("Unknown product kind.")
        for price in (query.minPrice, query.maxPrice):
            if price is not None and not 0 <= price < 1e15:
                raise RuleViolation("Enter a price of zero or more.")
        if query.minPrice is not None and query.maxPrice is not None and query.minPrice > query.maxPrice:
            raise RuleViolation("The lowest price is above the highest price.")
        for key, value in query.kindFilters.items():
            if key[:3] in ("min", "max") and key[3:4].isupper():
                try:
                    float(value)
                except ValueError:
                    raise RuleViolation(f"Enter a number for {key}.") from None

    @staticmethod
    def _result(products: List[Product], emptyStatus: str = SearchResult.NO_MATCH) -> SearchResult:
        return SearchResult(products=products, status=SearchResult.OK if products else emptyStatus)
