import json

from application.service.ParsedQuery import ParsedQuery
from domain.ProductRevision import ProductRevision
from domain.Shop import Shop
from domain.errors import AccessDenied, NotFound, RuleViolation
from infrastructure.ProductRepository import SUBTYPES
from tests.support import MarketplaceTest


class CatalogueTest(MarketplaceTest):

    def revision(self, sku="SNK-M", facts=None, variants=None, images=None):
        product = self.variant(sku).product
        current = product.productRevision[0]
        options = [dict(variantId=v.variantId, sku=v.sku, price=v.price, saleStatus=v.saleStatus,
                        optionValues=json.loads(v.optionValues)) for v in product.productVariant]
        return ProductRevision(
            product=product, proposedFacts=json.dumps({**json.loads(current.proposedFacts), **(facts or {})}),
            variantChanges=json.dumps(variants or options),
            imageReferences=current.imageReferences if images is None else json.dumps(images))

    def testPublishedOfferStaysUntilApproval(self):
        seller = self.sellers["green"]
        draft = self.market.seller.saveRevision(seller, self.revision(facts={"name": "Sansevieria"}))
        self.assertEqual(draft.version, 2)
        with self.assertRaises(RuleViolation):  # one open revision at a time
            self.market.seller.saveRevision(seller, self.revision())
        self.market.seller.submitRevision(seller, draft.revisionId)
        self.assertEqual(self.variant("SNK-M").product.name, "Snake Plant")
        self.market.moderation.reviewRevision(self.admin, draft.revisionId, "Approved", "")
        self.assertEqual(self.variant("SNK-M").product.name, "Sansevieria")
        self.assertEqual(self.stock("SNK-M"), (15, 0, 0))

    def testReturnNeedsAReason(self):
        seller = self.sellers["green"]
        draft = self.market.seller.saveRevision(seller, self.revision())
        self.market.seller.submitRevision(seller, draft.revisionId)
        with self.assertRaises(RuleViolation):
            self.market.moderation.reviewRevision(self.admin, draft.revisionId, "Returned", " ")
        returned = self.market.moderation.reviewRevision(self.admin, draft.revisionId, "Returned", "Blurry photo")
        self.assertEqual((returned.status, returned.reviewReasons), ("Returned", "Blurry photo"))
        with self.assertRaises(RuleViolation):
            self.market.moderation.reviewRevision(self.admin, draft.revisionId, "Approved", "")

    def testKindFactsSkuPriceAndPhotoAreChecked(self):
        seller, oak = self.sellers["green"], self.sellers["oak"]
        cases = [
            (seller, self.revision(facts={"careLevel": ""}), "Care level"),
            (oak, self.revision("CWT-OAK", facts={"material": None}), "Material"),
            (seller, self.revision(variants=[{"sku": "mon-s", "price": 1000}]), "already used"),
            (seller, self.revision(variants=[{"sku": "X", "price": 0}]), "above zero"),
            (seller, self.revision(images=[]), "photo")]
        for sellerId, revision, message in cases:
            with self.subTest(message):
                draft = self.market.seller.saveRevision(sellerId, revision)
                with self.assertRaisesRegex(RuleViolation, message):
                    self.market.seller.submitRevision(sellerId, draft.revisionId)
                self.market.database.execute("DELETE FROM ProductRevision WHERE revisionId = ?", [draft.revisionId])

    def testCategoryMustMatchTheKind(self):
        books = next(c for c in self.market.search.listCategories() if c.slug == "book-study")
        with self.assertRaises(RuleViolation):
            self.market.seller.saveRevision(self.sellers["green"], self.revision(facts={"categoryId": books.categoryId}))

    def testOtherSellersAreRefused(self):
        with self.assertRaises(NotFound):
            self.market.seller.saveRevision(self.sellers["oak"], self.revision())
        with self.assertRaises(NotFound):
            self.market.seller.updateStock(self.sellers["oak"], self.variant("SNK-M").variantId, 1, "x")

    def testUnapprovedShopCannotList(self):
        seller = self.market.accounts.register("new@northfield.test", "password1", "New", "090", "Seller").seller.sellerId
        with self.assertRaises(AccessDenied):
            self.market.seller.listStock(seller)
        shop = self.market.seller.submitShop(seller, Shop(shopName="New", contactDetail="x"))
        revision = ProductRevision(product=SUBTYPES["Book"](productKind="Book"), proposedFacts="{}",
                                   variantChanges="[]", imageReferences="[]")
        with self.assertRaises(RuleViolation):
            self.market.seller.saveRevision(seller, revision)
        self.market.moderation.reviewShop(self.admin, shop.shopId, "Returned", "Add a phone number")
        again = self.market.seller.submitShop(seller, Shop(shopName="New", contactDetail="090"))
        self.assertEqual((again.shopId, again.status), (shop.shopId, "Submitted"))

    def testSuspendedShopLeavesSearch(self):
        shop = self.variant("SNK-M").product.shop
        self.market.moderation.reviewShop(self.admin, shop.shopId, "Suspended", "Investigation")
        found = self.market.search.searchText("snake plant", ParsedQuery()).products
        self.assertNotIn("Snake Plant", [p.name for p in found])
        self.market.moderation.reviewShop(self.admin, shop.shopId, "Approved", "Cleared")
        self.assertIn("Snake Plant", [p.name for p in self.market.search.searchText("snake plant", ParsedQuery()).products])

    def testStockUpdateNeedsAReasonAndRespectsHolds(self):
        self.hold(quantity=3)
        seller, variantId = self.sellers["green"], self.variant("SNK-M").variantId
        for quantity, reason in ((2, "Recount"), (-1, "Recount"), (20, "")):
            with self.assertRaises(RuleViolation):
                self.market.seller.updateStock(seller, variantId, quantity, reason)
        self.market.seller.updateStock(seller, variantId, 20, "Delivery")
        self.assertEqual(self.stock("SNK-M"), (20, 3, 0))
        self.assertIn("Delivery", [m["reason"] for m in self.market.seller.stockMovements(seller, variantId)])
        low = [s.productVariant.sku for s in self.market.seller.listStock(seller, 5)]
        self.assertEqual(sorted(low), ["MON-L", "POT-H"])


class SearchTest(MarketplaceTest):

    def names(self, text="", **filters):
        self.result = self.market.search.searchText(text, ParsedQuery(**filters))
        return [p.name for p in self.result.products]

    def testBrowseShowsOnlyPurchasableOffers(self):
        names = self.names()
        self.assertEqual(len(names), 16)
        self.assertNotIn("Three-Drawer Unit", names)  # no free stock

    def testExactIdentifiers(self):
        self.assertEqual(self.names("978-1-000-00001-6"), ["Clean Systems"] * 2)
        self.assertEqual(self.names("AH-500NC"), ["Aura Over-Ear Headphones"])
        self.assertEqual(self.names("9781234567897"), [])
        self.assertEqual(self.result.status, "NoExactMatch")

    def testSkuOnlyInsideItsShop(self):
        shop = self.variant("CS-PB").product.shop.shopId
        self.assertEqual(self.names("CS-PB", shopId=shop), ["Clean Systems"])
        self.assertEqual({p.shop.shopId for p in self.result.products}, {shop})

    def testFiltersAndPriceWords(self):
        self.assertEqual(self.names(productKind="Furniture", kindFilters={"maxWidthCm": "90", "material": "oak"}),
                         ["Compact Writing Table", "Oak Bookshelf"])
        self.assertEqual(self.names("chair under 2 million", productKind="Furniture"), ["Linen Desk Chair"])
        self.assertTrue(all(p.productKind == "Book" for p in self.market.search.searchText(
            "design", ParsedQuery(productKind="Book")).products))
        for bad in (dict(minPrice=5, maxPrice=1), dict(productKind="Car"), dict(kindFilters={"maxWidthCm": "x"})):
            with self.assertRaises(RuleViolation):
                self.names("desk", **bad)

    def testVietnameseAliases(self):
        self.assertEqual(self.names("tai nghe chống ồn")[0], "Aura Over-Ear Headphones")
        self.assertEqual(self.names("cây cho phòng thiếu sáng")[0], "Snake Plant")

    def testSemanticMatchAndKeywordFallback(self):
        self.assertIn("Monstera Deliciosa", self.names("leafy greenery"))
        self.assertFalse(self.result.keywordFallback)
        self.encoder.broken = True
        self.assertEqual(self.names("leafy greenery"), [])
        self.assertEqual((self.result.status, self.result.keywordFallback), ("NoMatch", True))
        self.assertIn("Snake Plant", self.names("snake plant"))

    def testImageSearchUsesFiltersAndLiveStock(self):
        names = [p.name for p in self.market.search.searchImage("/tmp/desk-oak.jpg", ParsedQuery()).products]
        self.assertEqual(sorted(names), ["Compact Writing Table", "Walnut Work Desk"])
        self.market.seller.updateStock(self.sellers["oak"], self.variant("WWD-140").variantId, 0, "Sold")
        names = [p.name for p in self.market.search.searchImage("/tmp/desk-oak.jpg", ParsedQuery()).products]
        self.assertEqual(names, ["Compact Writing Table"])

    def testEmptyTranscript(self):
        self.assertEqual(self.market.search.transcribeVoice("x"), "indoor plant")
        self.speech.text = ""
        with self.assertRaises(RuleViolation):
            self.market.search.transcribeVoice("x")


class GuidanceTest(MarketplaceTest):

    def ask(self, question, sku="SNK-M"):
        return self.market.guidance.askProduct(self.variant(sku).product.productId, question)

    def testPassagesWithoutALanguageModel(self):
        answer = self.ask("How often should I water it?")
        self.assertEqual(answer.status, "PassagesOnly")
        self.assertIn("two to four weeks", answer.text)
        self.assertNotIn("every day", answer.text)  # superseded guide revision
        self.assertTrue(answer.sourceReferences)

    def testUnknownFactGivesALimit(self):
        self.assertEqual(self.ask("Who founded the factory?", "WWD-140").status, "InformationLimit")

    def testComposedAnswerCitesItsSources(self):
        self.composer.reply = lambda evidence: ("Answered", "Every two to four weeks.", [0])
        answer = self.ask("How often should I water it?")
        self.assertEqual((answer.status, answer.text), ("Answered", "Every two to four weeks."))
        self.assertEqual(len(answer.sourceReferences), 1)

    def testOnlyApprovedProductFactsAreSent(self):
        self.ask("water")
        self.assertTrue(all("revision" in e for e in self.composer.asked))

    def testUnavailableProduct(self):
        self.market.moderation.suspendProduct(self.admin, self.variant("SNK-M").product.productId, "Check")
        with self.assertRaises(NotFound):
            self.ask("water")
