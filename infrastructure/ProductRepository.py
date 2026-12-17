from __future__ import annotations

from typing import Any, Dict, List, Optional, Type

from domain.BookProduct import BookProduct
from domain.Category import Category
from domain.ElectronicsProduct import ElectronicsProduct
from domain.FurnitureProduct import FurnitureProduct
from domain.PlantProduct import PlantProduct
from domain.Product import Product
from domain.ProductRevision import ProductRevision
from domain.ProductVariant import ProductVariant
from domain.VariantStock import VariantStock
from domain.statuses import ProductKind, RevisionStatus
from infrastructure.Database import Database
from infrastructure.ShopRepository import ShopRepository

SUBTYPES: Dict[str, Type[Product]] = {
    ProductKind.PLANT: PlantProduct, ProductKind.BOOK: BookProduct,
    ProductKind.ELECTRONICS: ElectronicsProduct, ProductKind.FURNITURE: FurnitureProduct}


class ProductRepository:
    """Map Product and its four subtypes (table per subclass).

    A loaded product carries its shop, category, variants with their stock, and its current
    approved revision, which supplies the approved image references.
    """

    def __init__(self, database: Database, shops: ShopRepository) -> None:
        self._database = database
        self._shops = shops

    def findSearchable(self) -> List[Product]:
        rows = self._database.query("SELECT * FROM Product WHERE published = 1 ORDER BY productId")
        return [p for p in map(self._build, rows) if p.isSearchable()]

    def findByIds(self, ids: List[int]) -> List[Product]:
        """Return the products in the order of the given identifiers."""
        if not ids:
            return []
        rows = self._database.query(
            f"SELECT * FROM Product WHERE productId IN ({Database.marks(ids)})", ids)
        byId = {row["productId"]: row for row in rows}
        return [self._build(byId[i]) for i in dict.fromkeys(ids) if i in byId]

    def findById(self, productId: int) -> Optional[Product]:
        found = self.findByIds([productId])
        return found[0] if found else None

    def findByShop(self, shopId: int) -> List[Product]:
        rows = self._database.query("SELECT * FROM Product WHERE shopId = ? ORDER BY productId", (shopId,))
        return [self._build(row) for row in rows]

    def findVariant(self, variantId: int) -> Optional[ProductVariant]:
        row = self._database.queryOne("SELECT productId FROM ProductVariant WHERE variantId = ?", (variantId,))
        if row is None:
            return None
        return next(v for v in self.findById(row["productId"]).productVariant if v.variantId == variantId)

    def findSkuOwner(self, shopId: int, skuKey: str) -> Optional[int]:
        """Product that already uses this SKU in the shop (BR02)."""
        row = self._database.queryOne("SELECT productId FROM ProductVariant WHERE shopId = ? AND skuKey = ?",
                                      (shopId, skuKey))
        return row["productId"] if row else None

    def findCategories(self) -> List[Category]:
        return [Category(**row) for row in self._database.query("SELECT * FROM Category ORDER BY categoryId")]

    def saveCategory(self, category: Category) -> Category:
        category.categoryId = self._database.store("Category", "categoryId", category.categoryId,
                                                   {"slug": category.slug, "name": category.name})
        return category

    def save(self, product: Product) -> Product:
        product.productId = self._database.store("Product", "productId", product.productId, {
            "shopId": product.shop.shopId, "categoryId": product.category.categoryId, "name": product.name,
            "description": product.description, "productKind": product.productKind,
            "published": int(product.published)})
        if all(getattr(product, a) is not None for a, f in product.KIND_FIELDS.items() if f[2]):
            self._saveKindFacts(product)
        for variant in product.productVariant:
            variant.variantId = self._database.store("ProductVariant", "variantId", variant.variantId, {
                "shopId": product.shop.shopId, "productId": product.productId, "sku": variant.sku,
                "skuKey": variant.skuKey, "optionValues": variant.optionValues, "price": variant.price,
                "saleStatus": variant.saleStatus})
        return product

    def _saveKindFacts(self, product: Product) -> None:
        table, attributes = type(product).__name__, list(product.KIND_FIELDS)
        updates = ", ".join(f"{a} = excluded.{a}" for a in attributes)
        self._database.execute(
            f"INSERT INTO {table} (productId, {', '.join(attributes)}) "
            f"VALUES (?, {Database.marks(attributes)}) ON CONFLICT (productId) DO UPDATE SET {updates}",
            [product.productId] + [getattr(product, a) for a in attributes])

    def _build(self, row: Dict[str, Any]) -> Product:
        row = dict(row)
        kind = SUBTYPES[row["productKind"]]
        facts = self._database.queryOne(f"SELECT * FROM {kind.__name__} WHERE productId = ?",
                                        (row["productId"],)) or {}
        facts.pop("productId", None)
        for attribute, (_, python, _) in kind.KIND_FIELDS.items():
            if python is bool and facts.get(attribute) is not None:
                facts[attribute] = bool(facts[attribute])
        category = self._database.queryOne("SELECT * FROM Category WHERE categoryId = ?", (row.pop("categoryId"),))
        shop = self._shops.findById(row.pop("shopId"))
        row["published"] = bool(row["published"])
        product = kind(**row, **facts, shop=shop, category=Category(**category))
        product.productVariant = self._variants(product)
        approved = self._database.queryOne(
            "SELECT * FROM ProductRevision WHERE productId = ? AND status = ? ORDER BY version DESC LIMIT 1",
            (product.productId, RevisionStatus.APPROVED))
        if approved:
            product.productRevision = [buildRevision(approved, product)]
        return product

    def _variants(self, product: Product) -> List[ProductVariant]:
        variants = []
        rows = self._database.query("SELECT * FROM ProductVariant WHERE productId = ? ORDER BY variantId",
                                    (product.productId,))
        for row in rows:
            row.pop("shopId"), row.pop("productId")
            variant = ProductVariant(**row, product=product)
            stock = self._database.queryOne("SELECT * FROM VariantStock WHERE variantId = ?", (variant.variantId,))
            if stock:
                stock.pop("variantId")
                variant.variantStock = VariantStock(**stock, productVariant=variant)
            variants.append(variant)
        return variants


def buildRevision(row: Dict[str, Any], product: Product) -> ProductRevision:
    row = dict(row)
    row.pop("productId"), row.pop("reviewerStaffAccountId")
    row["imageReferences"] = row.pop("ImageReferences")
    return ProductRevision(**row, product=product)
