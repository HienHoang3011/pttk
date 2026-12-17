"""Composition root: the only place where the four layers are wired together."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Optional

from application.service.AccessPolicy import AccessPolicy
from application.service.AccountService import AccountService
from application.service.CartService import CartService
from application.service.CatalogueService import CatalogueService
from application.service.CheckoutService import CheckoutService
from application.service.InventoryService import InventoryService
from application.service.ModerationService import ModerationService
from application.service.OrderService import OrderService
from application.service.PaymentService import PaymentService
from application.service.ProductInformationService import ProductInformationService
from application.service.QueryUnderstanding import QueryUnderstanding
from application.service.ReportingService import ReportingService
from application.service.SearchService import SearchService
from application.service.SupportService import SupportService
from application.service.timing import utcNow
from config import Config
from infrastructure.AccountRepository import AccountRepository
from infrastructure.AnswerComposer import AnswerComposer
from infrastructure.AuditLog import AuditLog
from infrastructure.CartRepository import CartRepository
from infrastructure.CheckoutContextStore import CheckoutContextStore
from infrastructure.Database import Database
from infrastructure.KeywordIndex import KeywordIndex
from infrastructure.MultimodalEncoder import MultimodalEncoder
from infrastructure.OrderRepository import OrderRepository
from infrastructure.PaymentGateway import PaymentGateway
from infrastructure.PaymentRepository import PaymentRepository
from infrastructure.ProductFeedbackRepository import ProductFeedbackRepository
from infrastructure.ProductInformationSource import ProductInformationSource
from infrastructure.ProductRepository import ProductRepository
from infrastructure.ProductRevisionRepository import ProductRevisionRepository
from infrastructure.ProductVectorIndex import ProductVectorIndex
from infrastructure.ReportExporter import ReportExporter
from infrastructure.SandboxPaymentProvider import SandboxPaymentProvider
from infrastructure.ShopRepository import ShopRepository
from infrastructure.SpeechToTextAdapter import SpeechToTextAdapter
from infrastructure.StaffAccountRepository import StaffAccountRepository
from infrastructure.StockReservationRepository import StockReservationRepository
from infrastructure.SupportCaseRepository import SupportCaseRepository
from infrastructure.VariantStockRepository import VariantStockRepository
from presentation.controller.AccountController import AccountController
from presentation.controller.CartController import CartController
from presentation.controller.CheckoutController import CheckoutController
from presentation.controller.GuidanceController import GuidanceController
from presentation.controller.ModerationController import ModerationController
from presentation.controller.OrderController import OrderController
from presentation.controller.PaymentController import PaymentController
from presentation.controller.ReportController import ReportController
from presentation.controller.SearchController import SearchController
from presentation.controller.SellerController import SellerController
from presentation.controller.SupportController import SupportController


class Marketplace:
    """The wired application. The web layer talks to its controllers only."""

    def __init__(self, config: Optional[Config] = None, encoder=None, speech=None, composer=None) -> None:
        self.config = config = config or Config.fromEnvironment()
        if config.databasePath != ":memory:":
            Path(config.databasePath).parent.mkdir(parents=True, exist_ok=True)
        self.database = database = Database(config.databasePath)
        database.createSchema()

        accounts = AccountRepository(database)
        staff = StaffAccountRepository(database, accounts)
        shops = ShopRepository(database)
        self.products = products = ProductRepository(database, shops)
        revisions = ProductRevisionRepository(database, products, staff)
        stocks = VariantStockRepository(database)
        carts = CartRepository(database, products)
        self._reservations = reservations = StockReservationRepository(database, shops)
        payments = PaymentRepository(database, reservations)
        orders = OrderRepository(database, reservations, payments, products)
        cases = SupportCaseRepository(database, orders)
        audit = AuditLog(database)
        gateway = PaymentGateway(config.paymentSecret)
        policy = AccessPolicy(accounts, staff, shops)
        queries = QueryUnderstanding()

        self._search = SearchService(
            products, stocks, queries, KeywordIndex(),
            encoder or MultimodalEncoder(config.imageRoot, config.modelCache),
            ProductVectorIndex(),
            speech or SpeechToTextAdapter(config.whisperModel, config.modelCache))
        information = ProductInformationService(
            products, ProductInformationSource(config.guideRoot),
            composer or AnswerComposer(config.geminiApiKey, config.geminiModel), queries)
        catalogue = CatalogueService(database, shops, products, revisions, policy)
        self._checkout = CheckoutService(database, carts, products, stocks, reservations, payments, orders,
                                         CheckoutContextStore(database), policy, audit, config.holdMinutes)
        orderService = OrderService(database, orders, stocks, policy, audit)

        self.accounts = AccountController(AccountService(database, accounts, policy, audit))
        self.search = SearchController(self._search)
        self.guidance = GuidanceController(information)
        self.cart = CartController(CartService(database, carts, products, policy))
        self.checkout = CheckoutController(self._checkout)
        self.payment = PaymentController(
            PaymentService(database, payments, reservations, gateway, self._checkout, policy, audit))
        self.orders = OrderController(orderService)
        self.seller = SellerController(catalogue, InventoryService(database, products, stocks, policy, audit))
        self.moderation = ModerationController(
            ModerationService(database, shops, products, revisions, catalogue, policy, audit))
        self.support = SupportController(
            SupportService(database, cases, orders, ProductFeedbackRepository(database), orderService, policy, audit))
        self.reports = ReportController(
            ReportingService(orders, payments, products, shops, cases, ReportExporter(), policy, config.exportFolder))
        self.paymentProvider = SandboxPaymentProvider(gateway)
        self._indexing = threading.Lock()

    def refreshIndex(self) -> None:
        with self._indexing:
            self._search.buildIndex()

    def releaseExpiredHolds(self) -> int:
        """Return expired units to sale, also for customers who never came back."""
        now = utcNow()
        return sum(self._checkout.releaseExpiredHold(r.reservationId, now)
                   for r in self._reservations.findExpired(now))

    def runInBackground(self, stop: threading.Event, interval: float = 15) -> None:
        """Build the index once, then release expired holds until the server stops."""
        def index() -> None:
            try:
                self.refreshIndex()
            except Exception:
                logging.exception("The search index could not be built")

        def sweep() -> None:
            while not stop.wait(interval):
                try:
                    self.releaseExpiredHolds()
                except Exception:
                    logging.exception("Expired holds could not be released")
        threading.Thread(target=index, daemon=True).start()
        threading.Thread(target=sweep, daemon=True).start()


if __name__ == "__main__":
    from presentation.web.server import main
    main()
