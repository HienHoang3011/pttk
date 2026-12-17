from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, ClassVar, Dict, List, Optional, Tuple

from domain.ProductVariant import ProductVariant
from domain.errors import RuleViolation
from domain.statuses import RevisionStatus

if TYPE_CHECKING:
    from domain.Category import Category
    from domain.ProductRevision import ProductRevision
    from domain.Shop import Shop


@dataclass(eq=False)
class Product:
    """Shop-owned listing. Every stored product is one of the four subtypes."""

    productId: Optional[int] = None
    name: Optional[str] = None
    description: Optional[str] = None
    productKind: Optional[str] = None
    published: bool = False

    shop: Optional[Shop] = field(default=None, repr=False)                            # 1
    category: Optional[Category] = field(default=None, repr=False)                    # 1
    productRevision: List[ProductRevision] = field(default_factory=list, repr=False)  # 0..*
    productVariant: List[ProductVariant] = field(default_factory=list, repr=False)    # 0..*

    #: attribute -> (label, python type, required) for the fields of one kind (BR03)
    KIND_FIELDS: ClassVar[Dict[str, Tuple[str, type, bool]]] = {}

    def isSearchable(self) -> bool:
        return bool(self.published) and self.shop is not None and self.shop.canSell()

    def specifications(self) -> List[str]:
        """Facts of the selected kind. Each subtype overrides this operation."""
        return []

    def searchDocument(self) -> str:
        parts = [self.name, self.description, self.category.name if self.category else None]
        return "\n".join([p for p in parts if p] + self.specifications())

    def applyApprovedRevision(self, revision: ProductRevision) -> None:
        """Publish the facts and variants of an approved revision of this product."""
        if revision.product is not self:
            raise RuleViolation("The revision belongs to another product.")
        if revision.status != RevisionStatus.APPROVED:
            raise RuleViolation("Only an approved revision can be published.")
        facts = json.loads(revision.proposedFacts)
        self.name, self.description = facts["name"], facts["description"]
        for attribute in self.KIND_FIELDS:
            setattr(self, attribute, facts.get(attribute))
        for change in json.loads(revision.variantChanges):
            self._applyVariantChange(change)
        self.published = True

    def _applyVariantChange(self, change: dict) -> None:
        key = ProductVariant.normaliseSku(change["sku"])
        variant = next((v for v in self.productVariant
                        if v.variantId == change.get("variantId") and v.variantId is not None
                        or v.skuKey == key), None)
        if variant is None:
            variant = ProductVariant(product=self)
            self.productVariant.append(variant)
        variant.sku, variant.skuKey = change["sku"].strip(), key
        variant.optionValues = json.dumps(change.get("optionValues") or {}, ensure_ascii=False)
        variant.price = float(change["price"])
        variant.saleStatus = change["saleStatus"]

    def _facts(self, *lines: Tuple[str, object, str]) -> List[str]:
        """Format (label, value, unit) and leave out the facts that are not recorded."""
        result = []
        for label, value, unit in lines:
            if value is None or value == "":
                continue
            if isinstance(value, bool):
                value = "yes" if value else "no"
            elif isinstance(value, float) and value.is_integer():
                value = int(value)
            result.append(f"{label}: {value}{unit}")
        return result
