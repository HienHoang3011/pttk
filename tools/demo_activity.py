"""A few past purchases, reviews and cases, created through the same services as real ones."""

from urllib.parse import parse_qsl, urlsplit

from application.service.CheckoutRequest import CheckoutRequest
from application.service.SupportRequest import SupportRequest
from infrastructure.ShopRepository import ShopRepository

# buyer, [(sku, quantity)] of one shop, payment outcome, progress, {sku: (rating, comment)}
PURCHASES = [
    ("mai", [("SNK-M", 1), ("POT-N", 2)], "approve", "complete", {"SNK-M": (5, "Healthy plant, packed with care."), "POT-N": (4, "Grew new leaves in two weeks.")}),
    ("khoa", [("SNK-M", 2)], "approve", "complete", {"SNK-M": (4, "Smaller than I imagined, but very easy to keep.")}),
    ("an", [("CS-PB", 1)], "approve", "complete", {"CS-PB": (5, "Clear examples. I use it every week at work.")}),
    ("khoa", [("AH500-BK", 1)], "approve", "complete", {"AH500-BK": (5, "The bus is finally quiet.")}),
    ("mai", [("CWT-OAK", 1)], "approve", "complete", {"CWT-OAK": (5, "Fits my studio and the drawer runs smoothly.")}),
    ("an", [("PB-20S-TEAL", 1)], "approve", "complete", {"PB-20S-TEAL": (4, "Good sound for its size.")}),
    ("an", [("MOTWSO-158", 1)], "approve", "complete", {"MOTWSO-158": (4, "Comfortable for two. The legs took ten minutes.")}),
    ("customer", [("QH-PB", 1)], "approve", "complete", {}),
    ("mai", [("VC65-EU", 1)], "approve", "process", {}),
    ("khoa", [("LDC-BG", 2)], "approve", "", {}),
    ("an", [("MON-S", 1)], "decline", "", {}),
    ("mai", [("BK-014-PB", 1)], "wrong-amount", "", {}),
]
NAMES = {"mai": "Mai Tran", "khoa": "Khoa Le", "an": "An Pham"}


def createActivity(market, password: str) -> None:
    buyers = {"customer": market.accounts.signIn("customer@northfield.test", password).customer.customerId}
    for name, fullName in NAMES.items():
        buyers[name] = market.accounts.register(f"{name}@northfield.test", password, fullName, "0987654321",
                                                "Customer").customer.customerId
    shops = ShopRepository(market.database)
    for number, (buyer, lines, outcome, progress, reviews) in enumerate(PURCHASES):
        customerId = buyers[buyer]
        for sku, quantity in lines:
            row = market.database.queryOne("SELECT variantId FROM ProductVariant WHERE sku = ?", [sku])
            cart = market.cart.addItem(customerId, row["variantId"], quantity)
        shop = market.products.findVariant(row["variantId"]).product.shop
        hold = market.checkout.beginCheckout(customerId, CheckoutRequest(
            cartId=cart.cartId, shopId=shop.shopId, requestReference=f"demo-{number}",
            expectedTotal=cart.shopSubtotal(shop.shopId), address="18 Pho Hue, Ha Noi",
            receiverName=NAMES.get(buyer, "Linh Customer"), receiverPhone="0987654321"))
        session = market.payment.startPayment(customerId, hold.checkoutRef, "Card")
        query = dict(parse_qsl(urlsplit(session.redirectUrl).query))
        order = market.payment.receiveProviderResult(*market.paymentProvider.respond(query, outcome)).order
        if order is None:
            continue
        sellerId = shops.findById(shop.shopId).seller.sellerId
        if progress:
            market.orders.startProcessing(sellerId, order.orderId)
        if progress == "complete":
            market.orders.completeOrder(sellerId, order.orderId)
        for item in order.items:
            if item.skuSnapshot in reviews:
                market.support.submitFeedback(customerId, item.orderItemId, *reviews[item.skuSnapshot])
        if buyer == "khoa" and not progress:
            market.support.openCase(customerId, order.orderId, SupportRequest("I ordered two by mistake.", cancellation=True))
        if buyer == "mai" and lines[0][0] == "CWT-OAK":
            case = market.support.openCase(customerId, order.orderId, SupportRequest(
                "One screw was missing from the box.", "Photo of the parts bag, shared by email"))
            market.support.respond(sellerId, case.supportCaseId, "Sorry about that. We can send the screw today.")
