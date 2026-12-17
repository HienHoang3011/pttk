from __future__ import annotations

import json
import re
from typing import Any, List, Optional

from application.service.AccessPolicy import AccessPolicy
from application.service.timing import utcNow
from domain.Category import Category
from domain.Product import Product
from domain.ProductRevision import ProductRevision
from domain.ProductVariant import ProductVariant
from domain.Shop import Shop
from domain.errors import NotFound, RuleViolation
from domain.statuses import RevisionStatus, SaleStatus, ShopStatus
from infrastructure.Database import Database
from infrastructure.ProductRepository import ProductRepository
from infrastructure.ProductRevisionRepository import ProductRevisionRepository
from infrastructure.ShopRepository import ShopRepository


class CatalogueService:
    """Shop applications and listing revisions of one seller."""

    def __init__(self, database: Database, shops: ShopRepository, products: ProductRepository,
                 revisions: ProductRevisionRepository, policy: AccessPolicy) -> None:
        self._database = database
        self._shops = shops
        self._products = products
        self._revisions = revisions
        self._policy = policy

    # Shop application (UC17)

    def findShop(self, sellerId: int) -> Optional[Shop]:
        return self._shops.findBySeller(self._policy.seller(sellerId).sellerId)

    def submitShop(self, sellerId: int, shop: Shop) -> Shop:
        """Submit a new application, or correct one that was returned."""
        seller = self._policy.seller(sellerId)
        if not (shop.shopName or "").strip() or not (shop.contactDetail or "").strip():
            raise RuleViolation("Enter the shop name and contact details.")

        def action() -> Shop:
            current = self._shops.findBySeller(sellerId)
            if current is None:
                current = Shop(seller=seller, createdAt=utcNow())
            elif current.status not in (ShopStatus.RETURNED, ShopStatus.SUBMITTED):
                raise RuleViolation(f"The application is already {current.status.lower()}.")
            current.shopName, current.contactDetail = shop.shopName.strip(), shop.contactDetail.strip()
            current.pickupAddress = (shop.pickupAddress or "").strip() or None
            current.status = ShopStatus.SUBMITTED
            return self._shops.save(current)
        return self._database.transaction(action)

    # Listings (UC07)

    def listProducts(self, sellerId: int) -> List[Product]:
        """Own listings, each with its full revision history, newest first."""
        products = self._products.findByShop(self._policy.shopOf(sellerId).shopId)
        for product in products:
            product.productRevision = self._revisions.findByProduct(product.productId)
        return products

    def saveRevision(self, sellerId: int, revision: ProductRevision) -> ProductRevision:
        """Create or update a draft. The published offer stays unchanged."""
        shop = self._requireApprovedShop(sellerId)
        facts, variants, images = self._readJson(revision)
        self._category(facts, revision.product.productKind)

        def action() -> ProductRevision:
            if revision.revisionId is not None:
                draft = self._owned(shop, revision.revisionId)
                if draft.status != RevisionStatus.DRAFT:
                    raise RuleViolation("Submitted facts are fixed. Create a new revision instead.")
            elif revision.product.productId is not None:
                product = self._products.findById(revision.product.productId)
                if product is None or product.shop.shopId != shop.shopId:
                    raise NotFound("The listing does not exist in your shop.")
                history = self._revisions.findByProduct(product.productId)
                if any(r.status in (RevisionStatus.DRAFT, RevisionStatus.SUBMITTED) for r in history):
                    raise RuleViolation("This listing already has a revision in progress.")
                draft = ProductRevision(product=product, version=history[0].version + 1 if history else 1)
            else:
                product = revision.product
                product.shop, product.published = shop, False
                product.category = self._category(facts, product.productKind)
                product.name = facts.get("name") or "Untitled listing"
                product.description = facts.get("description") or ""
                draft = ProductRevision(product=self._products.save(product), version=1)
            if not draft.product.published:  # a listing that was never approved shows its draft name
                draft.product.name = facts.get("name") or draft.product.name
                draft.product.category = self._category(facts, draft.product.productKind)
                self._products.save(draft.product)
            draft.proposedFacts = json.dumps(facts, ensure_ascii=False)
            draft.variantChanges = json.dumps(variants, ensure_ascii=False)
            draft.imageReferences = json.dumps(images)
            return self._revisions.save(draft)
        return self._database.transaction(action)

    def submitRevision(self, sellerId: int, revisionId: int) -> ProductRevision:
        shop = self._requireApprovedShop(sellerId)

        def action() -> ProductRevision:
            revision = self._owned(shop, revisionId)
            self.validate(revision)
            revision.submit(utcNow())
            return self._revisions.save(revision)
        return self._database.transaction(action)

    def validate(self, revision: ProductRevision) -> None:
        """Required facts of the kind, prices, photos and SKU uniqueness (BR02, BR03)."""
        facts, variants, images = self._readJson(revision)
        product, problems = revision.product, []
        for attribute in ("name", "description"):
            if not facts.get(attribute):
                problems.append(f"Enter the {attribute}.")
        for attribute, (label, _, required) in product.KIND_FIELDS.items():
            if required and facts.get(attribute) in (None, ""):
                problems.append(f"Enter: {label}.")
        self._category(facts, product.productKind)
        if not images:
            problems.append("Add at least one photo.")
        if not any(v["saleStatus"] == SaleStatus.ACTIVE for v in variants):
            problems.append("Add at least one active option.")
        ownIds, keys = {v.variantId for v in product.productVariant}, set()
        for variant in variants:
            key = ProductVariant.normaliseSku(variant["sku"])
            if not key:
                problems.append("Every option needs a SKU.")
            elif key in keys or self._products.findSkuOwner(product.shop.shopId, key) not in (
                    None, product.productId):
                problems.append(f"SKU {variant['sku']} is already used in your shop.")
            keys.add(key)
            if variant["price"] <= 0:
                problems.append(f"Enter a price above zero for SKU {variant['sku']}.")
            if variant.get("variantId") is not None and variant["variantId"] not in ownIds:
                problems.append("An option belongs to another listing.")
        if problems:
            raise RuleViolation(" ".join(dict.fromkeys(problems)))

    # Helpers

    def _requireApprovedShop(self, sellerId: int) -> Shop:
        shop = self._policy.shopOf(sellerId)
        if not shop.canSell():
            raise RuleViolation("Your shop must be approved and active before you manage listings.")
        return shop

    def _owned(self, shop: Shop, revisionId: int) -> ProductRevision:
        revision = self._revisions.findById(revisionId)
        if revision is None or revision.product.shop.shopId != shop.shopId:
            raise NotFound("The revision does not exist in your shop.")
        return revision

    def _category(self, facts: dict, kind: str) -> Category:
        """A category slug starts with its product kind, for example plant-indoor."""
        category = next((c for c in self._products.findCategories()
                         if c.categoryId == facts.get("categoryId")), None)
        if category is None or not category.slug.startswith(kind.lower() + "-"):
            raise RuleViolation("Choose a category that matches the product kind.")
        return category

    def _readJson(self, revision: ProductRevision):
        try:
            facts = json.loads(revision.proposedFacts)
            variants = json.loads(revision.variantChanges)
            images = json.loads(revision.imageReferences)
            if not (isinstance(facts, dict) and isinstance(variants, list) and isinstance(images, list)):
                raise ValueError
        except (TypeError, ValueError):
            raise RuleViolation("The listing data is not valid.") from None
        kindFields = revision.product.KIND_FIELDS
        clean = {"name": self._text(facts.get("name")), "description": self._text(facts.get("description")),
                 "categoryId": self._convert(facts.get("categoryId"), int, "Category")}
        for attribute, (label, python, _) in kindFields.items():
            clean[attribute] = self._convert(facts.get(attribute), python, label)
        return clean, [self._variant(v) for v in variants], self._images(images)

    def _variant(self, data: Any) -> dict:
        if not isinstance(data, dict) or not isinstance(data.get("optionValues") or {}, dict):
            raise RuleViolation("An option is not valid.")
        status = data.get("saleStatus") or SaleStatus.ACTIVE
        if status not in (SaleStatus.ACTIVE, SaleStatus.INACTIVE):
            raise RuleViolation("An option is either active or inactive.")
        options = {self._text(k): self._text(str(v)) for k, v in (data.get("optionValues") or {}).items()}
        return {"variantId": self._convert(data.get("variantId"), int, "Option"),
                "sku": self._text(data.get("sku")) or "", "price": self._convert(data.get("price"), int, "Price") or 0,
                "optionValues": {k: v for k, v in options.items() if k and v}, "saleStatus": status}

    @staticmethod
    def _images(images: list) -> List[str]:
        if len(images) > 6 or not all(isinstance(i, str) and re.fullmatch(r"[\w-]+\.(png|jpe?g)", i) for i in images):
            raise RuleViolation("A photo reference is not valid.")
        return images

    @staticmethod
    def _text(value: Any) -> Optional[str]:
        return str(value).strip()[:2000] or None if value is not None else None

    @classmethod
    def _convert(cls, value: Any, python: type, label: str) -> Any:
        if value is None or value == "":
            return None
        if python is str:
            return cls._text(value)
        if python is bool:
            return value if isinstance(value, bool) else str(value).lower() in ("1", "true", "yes")
        try:
            number = float(value)
            if not 0 <= number < 1e12 or (python is int and not number.is_integer()):
                raise ValueError
            return python(number)
        except (TypeError, ValueError):
            raise RuleViolation(f"{label} must be a {'whole ' if python is int else ''}number "
                                "of zero or more.") from None
