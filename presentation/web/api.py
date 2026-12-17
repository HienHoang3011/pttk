"""JSON routes. Each route reads the request, calls one controller operation and builds the reply."""

from __future__ import annotations

import io
import json
import re
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from PIL import Image, ImageOps, UnidentifiedImageError

from app import Marketplace
from application.service.CheckoutRequest import CheckoutRequest
from application.service.ParsedQuery import ParsedQuery
from application.service.ReportQuery import ReportQuery
from application.service.SupportRequest import SupportRequest
from domain.Account import Account
from domain.ProductRevision import ProductRevision
from domain.Shop import Shop
from domain.errors import AccessDenied, NotFound, RuleViolation
from domain.statuses import ProductKind
from infrastructure.ProductRepository import SUBTYPES
from presentation.web import views

ROUTES: List[Tuple[str, "re.Pattern[str]", Callable]] = []
Image.MAX_IMAGE_PIXELS = 40_000_000
AUDIO_TYPES = {"audio/webm": ".webm", "audio/ogg": ".ogg", "audio/mp4": ".m4a", "audio/wav": ".wav",
               "audio/x-wav": ".wav", "audio/mpeg": ".mp3"}


def route(method: str, path: str):
    """Register a handler. {name} matches one path segment and {name:int} a number."""
    pattern = re.sub(r"{(\w+)}", r"(?P<\1>[\\w-]+)", re.sub(r"{(\w+):int}", r"(?P<\1>\\d{1,12})", path))

    def register(handler: Callable) -> Callable:
        ROUTES.append((method, re.compile(pattern + "$"), handler))
        return handler
    return register


class Request:
    """One authenticated HTTP request, without any transport detail."""

    def __init__(self, market: Marketplace, account: Optional[Account], query: Dict[str, str],
                 body: bytes = b"", contentType: str = "") -> None:
        self.market, self.account, self.query, self.body, self.contentType = market, account, query, body, contentType
        self.signInAs: Optional[int] = None
        self.signOut = False

    @property
    def customerId(self) -> Optional[int]:
        return self.account.customer.customerId if self.account and self.account.customer else None

    @property
    def sellerId(self) -> Optional[int]:
        return self.account.seller.sellerId if self.account and self.account.seller else None

    @property
    def staffId(self) -> Optional[int]:
        return self.account.staffAccount.staffAccountId if self.account and self.account.staffAccount else None

    def json(self) -> Dict[str, Any]:
        try:
            data = json.loads(self.body or b"{}")
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise RuleViolation("The request is not valid.")
        return data

    def text(self, data: Dict[str, Any], name: str) -> str:
        value = data.get(name)
        if value is not None and not isinstance(value, str):
            raise RuleViolation(f"The value of {name} is not valid.")
        return (value or "")[:4000]

    def number(self, data: Dict[str, Any], name: str) -> int:
        value = data.get(name)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value \
                or abs(value) > 1e12 or value != int(value):
            raise RuleViolation(f"The value of {name} must be a whole number.")
        return int(value)

    def upload(self, suffix: str) -> "tempfile._TemporaryFileWrapper":
        """Query media exists only while the request runs."""
        file = tempfile.NamedTemporaryFile(suffix=suffix)
        file.write(self.body)
        file.flush()
        return file


def picture(body: bytes) -> Image.Image:
    """Decode, apply the rotation and drop the metadata, such as a photo's location."""
    try:
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(body), formats=("JPEG", "PNG", "WEBP"))).convert("RGB")
        image.thumbnail((1200, 1200))
        return image
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise RuleViolation("Choose a JPEG, PNG or WebP picture.") from None


def filters(query: Dict[str, str]) -> ParsedQuery:
    def number(name: str, convert: type):
        try:
            return convert(query[name]) if query.get(name) else None
        except ValueError:
            raise RuleViolation(f"Enter a number for {name}.") from None
    kindFilters = {k[2:]: v for k, v in query.items() if k.startswith("f.") and v.strip()}
    return ParsedQuery(categoryId=number("categoryId", int), productKind=query.get("kind") or None,
                       minPrice=number("minPrice", float), maxPrice=number("maxPrice", float),
                       shopId=number("shopId", int), kindFilters=kindFilters)


# Accounts

@route("GET", "/api/me")
def me(r: Request):
    return {"account": r.account and views.account(r.account),
            "cartCount": views.cart(r.market.cart.getCart(r.customerId))["count"] if r.customerId else 0}


@route("POST", "/api/sign-in")
def signIn(r: Request):
    data = r.json()
    account = r.market.accounts.signIn(r.text(data, "email"), r.text(data, "password"))
    r.signInAs = account.accountId
    return {"account": views.account(account)}


@route("POST", "/api/register")
def register(r: Request):
    data = r.json()
    account = r.market.accounts.register(*(r.text(data, n) for n in (
        "email", "password", "displayName", "phoneNumber", "profile", "businessContactName")))
    r.signInAs = account.accountId
    return {"account": views.account(account)}


@route("POST", "/api/sign-out")
def signOut(r: Request):
    r.signOut = True
    return {}


# Discovery

@route("GET", "/api/catalogue")
def catalogue(r: Request):
    return {"kinds": {kind: {k: {"label": label, "type": python.__name__, "required": required}
                             for k, (label, python, required) in SUBTYPES[kind].KIND_FIELDS.items()}
                      for kind in ProductKind.ALL},
            "categories": [{"categoryId": c.categoryId, "slug": c.slug, "name": c.name}
                           for c in r.market.search.listCategories()]}


@route("GET", "/api/search")
def search(r: Request):
    return views.searchResult(r.market.search.searchText(r.query.get("q", ""), filters(r.query)),
                              r.market.support.reviewsOf)


@route("POST", "/api/search/image")
def searchImage(r: Request):
    image = picture(r.body)
    with tempfile.NamedTemporaryFile(suffix=".jpg") as file:
        image.save(file, "JPEG", quality=92)
        file.flush()
        return views.searchResult(r.market.search.searchImage(file.name, filters(r.query)), r.market.support.reviewsOf)


@route("POST", "/api/search/voice")
def searchVoice(r: Request):
    suffix = AUDIO_TYPES.get(r.contentType.split(";")[0].strip())
    if suffix is None:
        raise RuleViolation("This recording format is not supported.")
    with r.upload(suffix) as file:
        return {"transcript": r.market.search.transcribeVoice(file.name)}


@route("GET", "/api/products/{productId:int}")
def product(r: Request, productId: str):
    found = r.market.search.viewProduct(int(productId))
    if found is None:
        raise NotFound("This product is not available.")
    return views.product(found, r.market.support.reviewsOf(found.productId))


@route("POST", "/api/products/{productId:int}/questions")
def ask(r: Request, productId: str):
    data = r.json()
    variantId = r.number(data, "variantId") if data.get("variantId") is not None else None
    answer = r.market.guidance.askProduct(int(productId), r.text(data, "question"), variantId)
    return {"text": answer.text, "sources": answer.sourceReferences, "status": answer.status}


@route("GET", "/api/products/{productId:int}/guides")
def guides(r: Request, productId: str):
    return {"guides": [{"title": g["title"], "revision": g["revision"], "passages": [p["text"] for p in g["passages"]]}
                       for g in r.market.guidance.listGuides(int(productId))]}


# Cart, checkout and payment

@route("GET", "/api/cart")
def getCart(r: Request):
    return views.cart(r.market.cart.getCart(r.customerId))


@route("POST", "/api/cart")
def addItem(r: Request):
    data = r.json()
    return views.cart(r.market.cart.addItem(r.customerId, r.number(data, "variantId"), r.number(data, "quantity")))


@route("PUT", "/api/cart/{variantId:int}")
def updateItem(r: Request, variantId: str):
    return views.cart(r.market.cart.updateQuantity(r.customerId, int(variantId), r.number(r.json(), "quantity")))


@route("DELETE", "/api/cart/{variantId:int}")
def removeItem(r: Request, variantId: str):
    return views.cart(r.market.cart.removeItem(r.customerId, int(variantId)))


@route("POST", "/api/checkouts")
def beginCheckout(r: Request):
    data = r.json()
    request = CheckoutRequest(
        cartId=r.number(data, "cartId"), shopId=r.number(data, "shopId"), expectedTotal=r.number(data, "expectedTotal"),
        requestReference=r.text(data, "requestReference")[:80],
        **{n: r.text(data, n).strip()[:300] for n in ("address", "receiverName", "receiverPhone")})
    return views.reservation(r.market.checkout.beginCheckout(r.customerId, request))


@route("GET", "/api/checkouts")
def unfinished(r: Request):
    return {"checkouts": [views.checkout(o) for o in r.market.checkout.listUnfinished(r.customerId)]}


@route("GET", "/api/checkouts/{checkoutRef}")
def getCheckout(r: Request, checkoutRef: str):
    return views.checkout(r.market.checkout.getCheckout(r.customerId, checkoutRef))


@route("POST", "/api/checkouts/{checkoutRef}/payments")
def startPayment(r: Request, checkoutRef: str):
    session = r.market.payment.startPayment(r.customerId, checkoutRef, r.text(r.json(), "method"))
    return {"redirectUrl": session.redirectUrl}


# Customer orders

@route("GET", "/api/orders")
def customerOrders(r: Request):
    return {"orders": [views.order(o) for o in r.market.orders.listCustomerOrders(r.customerId)]}


@route("GET", "/api/orders/{orderCode}")
def viewOrder(r: Request, orderCode: str):
    order = r.market.orders.viewOrder(r.customerId, orderCode)
    if order is None:
        raise NotFound("This order does not exist.")
    cases = [c for c in r.market.support.listCustomerCases(r.customerId) if c.order.orderId == order.orderId]
    return {**views.order(order, r.market.orders.history(order)),
            "cases": [views.case(c, r.market.support.history(c)) for c in cases]}


@route("POST", "/api/orders/{orderId:int}/cases")
def openCase(r: Request, orderId: str):
    data = r.json()
    return views.case(r.market.support.openCase(r.customerId, int(orderId), SupportRequest(
        r.text(data, "reason"), r.text(data, "evidence"), data.get("cancellation") is True)))


@route("POST", "/api/cases/{caseId:int}/evidence")
def addEvidence(r: Request, caseId: str):
    return views.case(r.market.support.addEvidence(r.customerId, int(caseId), r.text(r.json(), "evidence")))


@route("POST", "/api/order-items/{itemId:int}/review")
def review(r: Request, itemId: str):
    data = r.json()
    r.market.support.submitFeedback(r.customerId, int(itemId), r.number(data, "rating"), r.text(data, "comment"))
    return {}


# Seller

@route("GET", "/api/seller/shop")
def sellerShop(r: Request):
    return {"shop": views.shop(r.market.seller.findShop(r.sellerId))}


@route("POST", "/api/seller/shop")
def submitShop(r: Request):
    data = r.json()
    shop = Shop(**{n: r.text(data, n)[:300] for n in ("shopName", "contactDetail", "pickupAddress")})
    return {"shop": views.shop(r.market.seller.submitShop(r.sellerId, shop))}


@route("GET", "/api/seller/products")
def sellerProducts(r: Request):
    return {"products": [views.listing(p) for p in r.market.seller.listProducts(r.sellerId)]}


@route("POST", "/api/seller/photos")
def uploadPhoto(r: Request):
    shop = r.market.seller.findShop(r.sellerId)
    if shop is None or not shop.canSell():
        raise AccessDenied("Your shop must be approved before you add photos.")
    image, name = picture(r.body), f"{uuid.uuid4().hex}.jpg"
    image.save(Path(r.market.config.imageRoot) / name, "JPEG", quality=88)
    return {"image": name}


@route("POST", "/api/seller/revisions")
def saveRevision(r: Request):
    data, kind = r.json(), None
    images = data.get("images") or []
    root = Path(r.market.config.imageRoot)
    if not isinstance(images, list) or not all(
            isinstance(i, str) and Path(i).name == i and (root / i).is_file() for i in images):
        raise RuleViolation("A photo reference is not valid.")
    if data.get("productId") is None:
        kind = data.get("kind")
        if kind not in ProductKind.ALL:
            raise RuleViolation("Choose a product kind.")
        product = SUBTYPES[kind](productKind=kind)
    else:
        productId = r.number(data, "productId")
        product = next((p for p in r.market.seller.listProducts(r.sellerId) if p.productId == productId), None)
        if product is None:
            raise NotFound("The listing does not exist in your shop.")
    revision = ProductRevision(
        revisionId=r.number(data, "revisionId") if data.get("revisionId") is not None else None, product=product,
        proposedFacts=json.dumps(data.get("facts")), variantChanges=json.dumps(data.get("variants")),
        imageReferences=json.dumps(images))
    return views.revision(r.market.seller.saveRevision(r.sellerId, revision))


@route("POST", "/api/seller/revisions/{revisionId:int}/submit")
def submitRevision(r: Request, revisionId: str):
    return views.revision(r.market.seller.submitRevision(r.sellerId, int(revisionId)))


@route("GET", "/api/seller/stock")
def sellerStock(r: Request):
    threshold = int(r.query["below"]) if r.query.get("below", "").isdigit() else None
    return {"stock": [views.stock(s) for s in r.market.seller.listStock(r.sellerId, threshold)]}


@route("PUT", "/api/seller/stock/{variantId:int}")
def updateStock(r: Request, variantId: str):
    data = r.json()
    return views.stock(r.market.seller.updateStock(
        r.sellerId, int(variantId), r.number(data, "saleable"), r.text(data, "reason")))


@route("GET", "/api/seller/stock/{variantId:int}/movements")
def movements(r: Request, variantId: str):
    return {"movements": r.market.seller.stockMovements(r.sellerId, int(variantId))}


@route("GET", "/api/seller/orders")
def shopOrders(r: Request):
    shop = r.market.seller.findShop(r.sellerId)
    orders = r.market.orders.listShopOrders(r.sellerId, shop.shopId) if shop else []
    return {"orders": [views.order(o) for o in orders]}


@route("POST", "/api/seller/orders/{orderId:int}/{action}")
def changeOrder(r: Request, orderId: str, action: str):
    operations = {"process": r.market.orders.startProcessing, "complete": r.market.orders.completeOrder}
    if action not in operations:
        raise NotFound("Unknown action.")
    return views.order(operations[action](r.sellerId, int(orderId)))


@route("GET", "/api/seller/cases")
def shopCases(r: Request):
    return {"cases": [views.case(c, r.market.support.history(c))
                      for c in r.market.support.listShopCases(r.sellerId)]}


@route("POST", "/api/seller/cases/{caseId:int}/response")
def respond(r: Request, caseId: str):
    return views.case(r.market.support.respond(r.sellerId, int(caseId), r.text(r.json(), "response")))


@route("GET", "/api/seller/report")
def shopReport(r: Request):
    return views.report(r.market.reports.viewShopReport(r.sellerId, reportQuery(r.query)))


# Staff

@route("GET", "/api/staff/cases")
def cases(r: Request):
    return {"cases": [views.case(c, r.market.support.history(c), r.market.orders.history(c.order))
                      for c in r.market.support.listCases(r.staffId)]}


@route("POST", "/api/staff/cases/{caseId:int}/decision")
def decide(r: Request, caseId: str):
    data = r.json()
    return views.case(r.market.support.decide(
        r.staffId, int(caseId), r.text(data, "decision"), r.text(data, "reason")))


@route("GET", "/api/staff/shops")
def shops(r: Request):
    return {"shops": [views.shop(s) for s in r.market.moderation.listShops(r.staffId)]}


@route("POST", "/api/staff/shops/{shopId:int}/review")
def reviewShop(r: Request, shopId: str):
    data = r.json()
    shop = r.market.moderation.reviewShop(r.staffId, int(shopId), r.text(data, "decision"), r.text(data, "reason"))
    refreshLater(r.market)
    return views.shop(shop)


@route("GET", "/api/staff/revisions")
def revisions(r: Request):
    return {"revisions": [views.revision(v) for v in r.market.moderation.listSubmittedRevisions(r.staffId)]}


@route("POST", "/api/staff/revisions/{revisionId:int}/review")
def reviewRevision(r: Request, revisionId: str):
    data = r.json()
    revision = r.market.moderation.reviewRevision(
        r.staffId, int(revisionId), r.text(data, "decision"), r.text(data, "reason"))
    refreshLater(r.market)
    return views.revision(revision)


@route("POST", "/api/staff/products/{productId:int}/suspend")
def suspendProduct(r: Request, productId: str):
    r.market.moderation.suspendProduct(r.staffId, int(productId), r.text(r.json(), "reason"))
    refreshLater(r.market)
    return {}


@route("GET", "/api/staff/accounts")
def accounts(r: Request):
    return {"accounts": [views.account(a) for a in r.market.accounts.listAccounts(r.staffId)]}


@route("POST", "/api/staff/accounts/{accountId:int}")
def administerAccount(r: Request, accountId: str):
    data = r.json()
    if "status" in data:
        account = r.market.accounts.setAccountStatus(
            r.staffId, int(accountId), r.text(data, "status"), r.text(data, "reason"))
    else:
        account = r.market.accounts.assignStaffRole(
            r.staffId, int(accountId), r.text(data, "role"), r.text(data, "reason"))
    return views.account(account)


@route("GET", "/api/staff/report")
def report(r: Request):
    return views.report(r.market.reports.viewReport(r.staffId, reportQuery(r.query)))


def reportQuery(query: Dict[str, str]) -> ReportQuery:
    number = lambda name: int(query[name]) if query.get(name, "").isdigit() else None
    below = number("below")
    return ReportQuery(query.get("from", ""), query.get("to", ""), number("shopId"), query.get("kind") or None,
                       5 if below is None else below)


def refreshLater(market: Marketplace) -> None:
    """Live eligibility already applies, so only new search entries wait for this."""
    threading.Thread(target=market.refreshIndex, daemon=True).start()
