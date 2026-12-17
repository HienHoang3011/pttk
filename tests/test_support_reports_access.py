import csv
from datetime import datetime, timedelta, timezone

from application.service.ReportQuery import ReportQuery
from application.service.SupportRequest import SupportRequest
from domain.errors import AccessDenied, NotFound, RuleViolation
from tests.support import MarketplaceTest

TODAY = datetime.now(timezone.utc).date()
PERIOD = (str(TODAY - timedelta(days=1)), str(TODAY + timedelta(days=1)))


class SupportTest(MarketplaceTest):

    def complete(self, order, shop="green"):
        self.market.orders.startProcessing(self.sellers[shop], order.orderId)
        return self.market.orders.completeOrder(self.sellers[shop], order.orderId)

    def cancellation(self, order):
        return self.market.support.openCase(self.customer, order.orderId, SupportRequest("Wrong size", cancellation=True))

    def testAcceptedCancellationReturnsStock(self):
        order = self.buy()
        case = self.cancellation(order)
        with self.assertRaises(RuleViolation):
            self.cancellation(order)
        self.market.support.decide(self.supporter, case.supportCaseId, "CancellationAccepted", "Not processed yet")
        self.assertEqual(self.market.orders.viewOrder(self.customer, order.orderCode).status, "Cancelled")
        self.assertEqual(self.stock("SNK-M"), (15, 0, 0))
        with self.assertRaises(RuleViolation):
            self.market.support.decide(self.supporter, case.supportCaseId, "Rejected", "Again")

    def testProcessingWinsOverCancellation(self):
        order = self.buy()
        case = self.cancellation(order)
        self.market.orders.startProcessing(self.sellers["green"], order.orderId)
        with self.assertRaises(RuleViolation):
            self.market.support.decide(self.supporter, case.supportCaseId, "CancellationAccepted", "Late")
        self.assertEqual(self.market.support.viewCase(self.supporter, case.supportCaseId).status, "CancellationRequested")
        self.assertEqual(self.stock("SNK-M"), (15, 0, 2))
        with self.assertRaises(RuleViolation):
            self.cancellation(order)

    def testCaseConversation(self):
        order = self.buy()
        case = self.market.support.openCase(self.customer, order.orderId, SupportRequest("Leaf is torn", "photo-1"))
        with self.assertRaises(NotFound):
            self.market.support.respond(self.sellers["oak"], case.supportCaseId, "Hi")
        self.market.support.respond(self.sellers["green"], case.supportCaseId, "We will check.")
        self.market.support.decide(self.supporter, case.supportCaseId, "RequestEvidence", "Send a photo of the pot")
        case = self.market.support.addEvidence(self.customer, case.supportCaseId, "photo-2")
        self.assertEqual((case.status, case.evidenceReference), ("Open", "photo-1\nphoto-2"))
        case = self.market.support.decide(self.supporter, case.supportCaseId, "Resolved", "Replacement agreed")
        self.assertEqual(case.sellerResponse, "We will check.")
        self.assertEqual(len(self.market.support.history(case)), 5)

    def testReviewNeedsACompletedPurchase(self):
        order = self.buy()
        item = order.items[0].orderItemId
        with self.assertRaises(RuleViolation):
            self.market.support.submitFeedback(self.customer, item, 5, "")
        self.complete(order)
        with self.assertRaises(NotFound):
            self.market.support.submitFeedback(self.newCustomer(), item, 5, "")
        for rating in (0, 6, True):
            with self.assertRaises(RuleViolation):
                self.market.support.submitFeedback(self.customer, item, rating, "")
        self.market.support.submitFeedback(self.customer, item, 4, "Healthy plant")
        with self.assertRaises(RuleViolation):
            self.market.support.submitFeedback(self.customer, item, 5, "")
        reviews = self.market.support.reviewsOf(self.variant("SNK-M").product.productId)
        self.assertEqual([(r.rating, r.comment) for r in reviews], [(4, "Healthy plant")])


class ReportTest(SupportTest):

    def testSalesAndPaymentsStaySeparate(self):
        self.complete(self.buy(reference="A"))
        self.buy("QH-PB", 1, reference="B")  # confirmed, not completed
        late = self.hold("AB120-WH", 1, reference="C")
        result = self.callback(late.checkoutRef)
        self.expire(late.checkoutRef)
        self.market.payment.receiveProviderResult(*result)
        report = self.market.reports.viewReport(self.manager, ReportQuery(*PERIOD))
        self.assertEqual((report.orderCount, report.completedSales), (2, 320000))
        self.assertEqual((report.appliedPaymentTotal, report.unappliedVerifiedTotal), (505000, 690000))
        books = self.market.reports.viewReport(self.manager, ReportQuery(*PERIOD, productKind="Book"))
        self.assertEqual((books.orderCount, books.completedSales, books.appliedPaymentTotal), (1, 0, 185000))
        own = self.market.reports.viewShopReport(self.sellers["green"], ReportQuery(*PERIOD, shopId=999))
        self.assertEqual((own.orderCount, own.completedSales), (1, 320000))
        self.assertTrue(all(s.productVariant.product.shop.shopName == "Green Corner" for s in own.lowAvailability))

    def testCsvStatesFiltersAndDefinitions(self):
        path = self.market.reports.exportReport(self.manager, ReportQuery(*PERIOD))
        with open(path, encoding="utf-8-sig", newline="") as file:
            rows = list(csv.reader(file))
        self.assertEqual(rows[0], ["Section", "Item", "Value", "Definition"])
        self.assertIn("completedSales", [r[1] for r in rows])

    def testInvalidPeriod(self):
        with self.assertRaises(RuleViolation):
            self.market.reports.viewReport(self.manager, ReportQuery("2026-02-01", "2026-01-01"))


class AccessTest(MarketplaceTest):

    def testPasswordsAreHashed(self):
        row = self.market.database.queryOne("SELECT passwordHash FROM Account LIMIT 1")
        self.assertTrue(row["passwordHash"].startswith("scrypt$"))
        with self.assertRaises(AccessDenied):
            self.market.accounts.signIn("customer@northfield.test", "wrong")
        with self.assertRaises(RuleViolation):
            self.market.accounts.register("CUSTOMER@northfield.test", "password1", "X", "090", "Customer")

    def testStaffRolesAreSeparate(self):
        calls = [lambda: self.market.moderation.reviewShop(self.manager, 1, "Suspended", "x"),
                 lambda: self.market.reports.viewReport(self.admin, ReportQuery(*PERIOD)),
                 lambda: self.market.support.listCases(self.admin),
                 lambda: self.market.accounts.listAccounts(self.supporter),
                 lambda: self.market.moderation.listShops(None)]
        for call in calls:
            with self.assertRaises(AccessDenied):
                call()

    def testRoleAndStatusChanges(self):
        account = self.market.accounts.register("staff@northfield.test", "password1", "S", "090", "Customer")
        self.market.accounts.assignStaffRole(self.admin, account.accountId, "Manager", "New manager")
        staffId = self.market.accounts.signIn("staff@northfield.test", "password1").staffAccount.staffAccountId
        self.market.reports.viewReport(staffId, ReportQuery(*PERIOD))
        self.market.accounts.assignStaffRole(self.admin, account.accountId, "", "Left the team")
        with self.assertRaises(AccessDenied):
            self.market.reports.viewReport(staffId, ReportQuery(*PERIOD))
        self.market.accounts.setAccountStatus(self.admin, account.accountId, "Suspended", "Abuse")
        with self.assertRaises(AccessDenied):
            self.market.accounts.signIn("staff@northfield.test", "password1")
        own = self.market.accounts.signIn("admin@northfield.test", "northfield").accountId
        with self.assertRaises(RuleViolation):
            self.market.accounts.setAccountStatus(self.admin, own, "Suspended", "x")
