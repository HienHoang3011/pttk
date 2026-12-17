import threading
from urllib.parse import parse_qsl, urlsplit

from domain.errors import AccessDenied, NotFound, RuleViolation
from tests.support import MarketplaceTest


class CheckoutTest(MarketplaceTest):

    def orders(self):
        return self.market.database.queryOne("SELECT COUNT(*) AS n FROM Orders")["n"]

    def testCartDoesNotHoldStockAndCheckoutDoes(self):
        self.market.cart.addItem(self.customer, self.variant("SNK-M").variantId, 2)
        self.assertEqual(self.stock("SNK-M"), (15, 0, 0))
        self.market.checkout.beginCheckout(self.customer, self.request(self.customer, "SNK-M"))
        self.assertEqual(self.stock("SNK-M"), (15, 2, 0))
        self.assertEqual(self.orders(), 0)

    def testApprovedPaymentCreatesOneOrder(self):
        self.market.cart.addItem(self.customer, self.variant("QH-PB").variantId, 1)
        hold = self.hold()
        result = self.callback(hold.checkoutRef)
        first = self.market.payment.receiveProviderResult(*result)
        again = self.market.payment.receiveProviderResult(*result)
        self.assertEqual(first.status, "Confirmed")
        self.assertEqual(first.order.orderCode, again.order.orderCode)
        self.assertEqual(self.orders(), 1)
        self.assertEqual(self.stock("SNK-M"), (15, 0, 2))
        self.assertTrue(first.payment.isApplied())
        # Only the bought shop group leaves the cart.
        self.assertEqual([i.productVariant.sku for i in self.market.cart.getCart(self.customer).items], ["QH-PB"])

    def testTamperedResultIsRejected(self):
        hold = self.hold()
        payload, signature = self.callback(hold.checkoutRef, "decline")
        with self.assertRaises(AccessDenied):
            self.market.payment.receiveProviderResult(payload.replace("Declined", "Approved"), signature)
        self.assertEqual(self.stock("SNK-M"), (15, 2, 0))

    def testDeclineReleasesOnceAndPendingWaits(self):
        hold = self.hold()
        pending = self.market.payment.receiveProviderResult(*self.callback(hold.checkoutRef, "pending"))
        self.assertEqual(pending.status, "Active")
        declined = self.callback(hold.checkoutRef, "decline")
        for _ in range(2):
            self.assertEqual(self.market.payment.receiveProviderResult(*declined).status, "Released")
        self.assertEqual(self.stock("SNK-M"), (15, 0, 0))
        self.assertEqual(self.orders(), 0)

    def testWrongAmountIsKeptButNotApplied(self):
        hold = self.hold()
        outcome = self.market.payment.receiveProviderResult(*self.callback(hold.checkoutRef, "wrong-amount"))
        self.assertIsNone(outcome.order)
        self.assertEqual(outcome.payment.status, "AmountMismatch")
        self.assertEqual(self.orders(), 0)

    def testLatePaymentIsNotApplied(self):
        hold = self.hold()
        result = self.callback(hold.checkoutRef)
        self.expire(hold.checkoutRef)
        outcome = self.market.payment.receiveProviderResult(*result)
        self.assertEqual((outcome.status, outcome.order), ("Expired", None))
        self.assertEqual((outcome.payment.status, outcome.payment.isApplied()), ("Approved", False))
        self.assertEqual(self.stock("SNK-M"), (15, 0, 0))

    def testSecondApprovedPaymentStaysUnapplied(self):
        hold = self.hold()
        one, two = self.callback(hold.checkoutRef), self.callback(hold.checkoutRef)
        self.market.payment.receiveProviderResult(*one)
        self.market.payment.receiveProviderResult(*two)
        rows = self.market.database.query("SELECT orderId FROM Payment WHERE status = 'Approved'")
        self.assertEqual(sorted(r["orderId"] is None for r in rows), [False, True])
        self.assertEqual(self.orders(), 1)

    def testExpiryReleasesOnce(self):
        hold = self.hold()
        self.expire(hold.checkoutRef)
        self.assertEqual([self.market.releaseExpiredHolds() for _ in range(2)], [1, 0])
        self.assertEqual(self.stock("SNK-M"), (15, 0, 0))

    def testRetryReturnsTheSameHold(self):
        hold = self.hold()
        request = self.request(self.customer, "SNK-M")
        self.assertEqual(self.market.checkout.beginCheckout(self.customer, request).reservationId, hold.reservationId)
        self.assertEqual(self.stock("SNK-M"), (15, 2, 0))
        with self.assertRaises(RuleViolation):
            self.market.checkout.beginCheckout(self.customer, self.request(self.customer, "SNK-M", address="Other"))

    def testChangedPriceNeedsANewReview(self):
        self.market.cart.addItem(self.customer, self.variant("SNK-M").variantId, 1)
        request = self.request(self.customer, "SNK-M")
        self.market.database.execute("UPDATE ProductVariant SET price = price + 1000 WHERE sku = 'SNK-M'")
        with self.assertRaisesRegex(RuleViolation, "total changed"):
            self.market.checkout.beginCheckout(self.customer, request)
        self.assertEqual(self.stock("SNK-M"), (15, 0, 0))

    def testOtherCustomersCannotUseTheCheckout(self):
        hold, other = self.hold(), self.newCustomer()
        with self.assertRaises(NotFound):
            self.market.checkout.getCheckout(other, hold.checkoutRef)
        with self.assertRaises(NotFound):
            self.market.payment.startPayment(other, hold.checkoutRef, "Card")
        with self.assertRaises(NotFound):
            self.market.checkout.beginCheckout(other, self.request(self.customer, "SNK-M", "R2"))

    def testLastUnitsAreNeverOversold(self):
        """Several connections compete for the two sand headphones."""
        customers = [self.newCustomer(f"c{i}") for i in range(6)]
        for customer in customers:
            self.market.cart.addItem(customer, self.variant("AH500-SD").variantId, 1)
        requests = [self.request(c, "AH500-SD", f"R{c}") for c in customers]
        markets, results, barrier = [self.connect() for _ in customers], [], threading.Barrier(len(customers))

        def run(market, customer, request):
            barrier.wait()
            try:
                market.checkout.beginCheckout(customer, request)
                results.append("held")
            except RuleViolation:
                results.append("refused")
        threads = [threading.Thread(target=run, args=a) for a in zip(markets, customers, requests)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual((results.count("held"), results.count("refused")), (2, 4))
        self.assertEqual(self.stock("AH500-SD"), (2, 2, 0))

    def testSameResultDeliveredConcurrently(self):
        result = self.callback(self.hold().checkoutRef)
        markets, codes, errors = [self.connect() for _ in range(5)], [], []

        def run(market):
            try:
                codes.append(market.payment.receiveProviderResult(*result).order.orderCode)
            except Exception as error:
                errors.append(error)
        threads = [threading.Thread(target=run, args=[m]) for m in markets]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual((errors, len(codes), len(set(codes))), ([], 5, 1))
        self.assertEqual(self.stock("SNK-M"), (15, 0, 2))


class OrderTest(MarketplaceTest):

    def testProcessingThenCompletion(self):
        order = self.buy()
        seller = self.sellers["green"]
        with self.assertRaises(RuleViolation):
            self.market.orders.completeOrder(seller, order.orderId)
        self.market.orders.startProcessing(seller, order.orderId)
        self.assertEqual(self.market.orders.completeOrder(seller, order.orderId).status, "Completed")
        self.assertEqual(self.stock("SNK-M"), (13, 0, 0))
        with self.assertRaises(RuleViolation):
            self.market.orders.completeOrder(seller, order.orderId)
        self.assertEqual(self.stock("SNK-M"), (13, 0, 0))
        events = [e["newState"] for e in self.market.orders.history(order)]
        self.assertEqual(sorted(events), ["Completed", "Confirmed", "Processing"])

    def testOtherShopsAndCustomersAreRefused(self):
        order = self.buy()
        with self.assertRaises(NotFound):
            self.market.orders.startProcessing(self.sellers["oak"], order.orderId)
        with self.assertRaises(NotFound):
            self.market.orders.listShopOrders(self.sellers["oak"], order.shop.shopId)
        self.assertIsNone(self.market.orders.viewOrder(self.newCustomer(), order.orderCode))

    def testSnapshotSurvivesSuspension(self):
        order = self.buy()
        self.market.moderation.suspendProduct(self.admin, self.variant("SNK-M").product.productId, "Check")
        saved = self.market.orders.viewOrder(self.customer, order.orderCode)
        self.assertEqual(saved.total, 320000)
