"""Saved evidence the customer and staff can see, guides, Vietnamese wording and the larger demo catalogue."""

import tempfile
import unittest
from pathlib import Path

import seed
from app import Marketplace
from application.service.QueryUnderstanding import QueryUnderstanding
from application.service.ReportQuery import ReportQuery
from domain.errors import NotFound
from tests.support import FakeComposer, FakeEncoder, FakeSpeech, MarketplaceTest
from tools.demo_activity import PURCHASES, createActivity

PERIOD = ("2020-01-01", "2099-12-31")


class CustomerViewTest(MarketplaceTest):

    def testUnfinishedCheckoutsShowPaymentsWithoutAnOrder(self):
        self.buy(reference="done")
        active = self.hold("QH-PB", 1, reference="active")
        wrong = self.hold("AB120-WH", 1, reference="wrong")
        self.market.payment.receiveProviderResult(*self.callback(wrong.checkoutRef, "wrong-amount"))
        abandoned = self.hold("CWT-OAK", 1, reference="abandoned")
        self.expire(abandoned.checkoutRef)
        self.market.releaseExpiredHolds()
        found = {o.checkoutRef: o for o in self.market.checkout.listUnfinished(self.customer)}
        self.assertEqual(set(found), {active.checkoutRef, wrong.checkoutRef})
        self.assertEqual(found[wrong.checkoutRef].payment.status, "AmountMismatch")
        self.assertEqual(self.market.checkout.listUnfinished(self.newCustomer()), [])

    def testGuidesOfAProduct(self):
        plant = self.variant("SNK-M").product.productId
        titles = [g["title"] for g in self.market.guidance.listGuides(plant)]
        self.assertIn("Snake Plant Sheet", titles)
        book = self.variant("CS-PB").product.productId
        self.assertNotIn("Snake Plant Sheet", [g["title"] for g in self.market.guidance.listGuides(book)])
        with self.assertRaises(NotFound):
            self.market.guidance.listGuides(99999)

    def testSelectedOptionReachesTheAssistant(self):
        variant = self.variant("MON-L")
        self.composer.reply = ("Answered", "Yes.", [1])
        self.market.guidance.askProduct(variant.product.productId, "Which size is the pot?", variant.variantId)
        self.assertTrue(any("Option the customer selected" in e for e in self.composer.asked))

    def testPendingPaymentsAreReportedApart(self):
        hold = self.hold("QH-PB", 1)
        self.market.payment.startPayment(self.customer, hold.checkoutRef, "Card")
        report = self.market.reports.viewReport(self.manager, ReportQuery(*PERIOD))
        self.assertEqual((len(report.pendingPayments), report.appliedPaymentTotal), (1, 0))
        other = self.market.reports.viewShopReport(self.sellers["green"], ReportQuery(*PERIOD))
        self.assertEqual(other.pendingPayments, [])


class WordingTest(unittest.TestCase):

    def testVietnameseBecomesCatalogueWords(self):
        describe = QueryUnderstanding().describe
        self.assertEqual(describe("chuột không dây"), "mouse wireless")
        self.assertEqual(describe("cây xương rồng"), "plant cactus")
        self.assertEqual(describe("xin chào"), "")
        self.assertEqual(describe("wireless mouse"), "wireless mouse")


class DemoDataTest(unittest.TestCase):

    def testFullCatalogueAndActivity(self):
        with tempfile.TemporaryDirectory() as folder:
            market = Marketplace(MarketplaceTest.configFor(Path(folder)), encoder=FakeEncoder(),
                                 speech=FakeSpeech(), composer=FakeComposer())
            self.addCleanup(market.database.close)
            seed.seed(market)
            createActivity(market, seed.PASSWORD)
            total = market.database.queryOne("SELECT COUNT(*) AS n FROM Product")["n"]
            orders = market.database.queryOne("SELECT COUNT(*) AS n FROM Orders")["n"]
            self.assertEqual(total, len(seed.CORE) + len(seed.EXTRA))
            self.assertEqual(orders, sum(p[2] == "approve" for p in PURCHASES))


if __name__ == "__main__":
    unittest.main()
