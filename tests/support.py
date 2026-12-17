"""A fully wired marketplace on a temporary database, with fakes for the slow or external parts."""

import tempfile
import unittest
from pathlib import Path

import seed
from app import Marketplace
from application.service.CheckoutRequest import CheckoutRequest
from config import Config
from domain.errors import ServiceUnavailable

CONCEPTS = ["plant", "book", "audio", "charger", "keyboard", "desk", "chair", "shelf"]


class FakeEncoder:
    """Map a text or a picture name to one concept, like a shared embedding space."""

    broken = False
    WORDS = {"monstera": 0, "snake-plant": 0, "pothos": 0, "peace-lily": 0, "leafy": 0, "greenery": 0,
             "book-code": 1, "book-novel": 1, "book-garden": 1, "headphones": 2, "earbuds": 2, "music": 2,
             "charger": 3, "keyboard": 4, "desk-oak": 5, "desk-walnut": 5, "chair": 6, "bookshelf": 7, "drawers": 7}

    def fit(self, products):
        if self.broken:
            raise ServiceUnavailable("off")

    def encodeText(self, text):
        self.fit(None)
        vector = [0.0] * (len(CONCEPTS) + 1)
        position = next((n for word, n in self.WORDS.items() if word in text.lower()), len(CONCEPTS))
        vector[position] = 1.0
        return vector

    encodeImage = encodeText


class FakeSpeech:
    text = "indoor plant"

    def transcribe(self, audioFile):
        return self.text


class FakeComposer:
    reply = None
    asked = None

    def compose(self, question, productName, evidence):
        self.asked = evidence
        if self.reply is None:
            raise ServiceUnavailable("off")
        return self.reply(evidence) if callable(self.reply) else self.reply


class MarketplaceTest(unittest.TestCase):
    """Each test starts from the same seeded data."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.template = Path(folder.name)
        market = Marketplace(cls.configFor(cls.template))
        seed.seed(market, seed.CORE)
        market.database.close()

    @staticmethod
    def configFor(folder):
        return Config(databasePath=str(folder / "test.db"), exportFolder=str(folder / "reports"), paymentSecret="secret")

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for file in self.template.glob("test*.db"):
            (self.folder / file.name).write_bytes(file.read_bytes())
        self.encoder, self.speech, self.composer = FakeEncoder(), FakeSpeech(), FakeComposer()
        self.market = self.connect()
        self.market.refreshIndex()
        signIn = lambda name: self.market.accounts.signIn(f"{name}@northfield.test", seed.PASSWORD)
        self.customer = signIn("customer").customer.customerId
        self.admin, self.supporter, self.manager = (
            signIn(n).staffAccount.staffAccountId for n in ("admin", "support", "manager"))
        self.sellers = {n: signIn(n).seller.sellerId for n in ("green", "pages", "volt", "oak", "corner")}

    def connect(self):
        market = Marketplace(self.configFor(self.folder), encoder=self.encoder, speech=self.speech,
                             composer=self.composer)
        self.addCleanup(market.database.close)
        return market

    # Shortcuts

    def variant(self, sku):
        row = self.market.database.queryOne("SELECT variantId FROM ProductVariant WHERE sku = ?", [sku])
        return self.market.products.findVariant(row["variantId"])

    def stock(self, sku):
        stock = self.variant(sku).variantStock
        return stock.saleableQty, stock.heldQty, stock.committedQty

    def newCustomer(self, name="second"):
        return self.market.accounts.register(f"{name}@northfield.test", "password1", name, "090", "Customer") \
            .customer.customerId

    def request(self, customer, sku, reference="R1", **changes):
        shop = self.variant(sku).product.shop
        cart = self.market.cart.getCart(customer)
        total = sum(i.productVariant.price * i.quantity for i in cart.itemsOfShop(shop.shopId))
        values = dict(cartId=cart.cartId, shopId=shop.shopId, requestReference=reference, expectedTotal=total,
                      address="1 Trang Tien", receiverName="Linh", receiverPhone="0901")
        return CheckoutRequest(**{**values, **changes})

    def hold(self, sku="SNK-M", quantity=2, customer=None, reference="R1"):
        customer = customer or self.customer
        self.market.cart.addItem(customer, self.variant(sku).variantId, quantity)
        return self.market.checkout.beginCheckout(customer, self.request(customer, sku, reference))

    def callback(self, checkoutRef, outcome="approve", customer=None, market=None):
        from urllib.parse import parse_qsl, urlsplit
        session = self.market.payment.startPayment(customer or self.customer, checkoutRef, "Card")
        query = dict(parse_qsl(urlsplit(session.redirectUrl).query))
        return self.market.paymentProvider.respond(query, outcome)

    def buy(self, sku="SNK-M", quantity=2, reference="R1"):
        hold = self.hold(sku, quantity, reference=reference)
        return self.market.payment.receiveProviderResult(*self.callback(hold.checkoutRef)).order

    def expire(self, checkoutRef):
        self.market.database.execute(
            "UPDATE StockReservation SET expriresAt = '2020-01-01T00:00:00.000000+00:00' WHERE checkoutRef = ?",
            [checkoutRef])
