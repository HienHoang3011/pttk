"""Turn domain objects into JSON values. Password hashes and internal keys never leave here."""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, List, Optional

from application.service.CheckoutOutcome import CheckoutOutcome
from application.service.ReportResult import ReportResult
from application.service.SearchResult import SearchResult
from domain.Account import Account
from domain.Cart import Cart
from domain.Order import Order
from domain.Product import Product
from domain.ProductFeedback import ProductFeedback
from domain.ProductRevision import ProductRevision
from domain.ProductVariant import ProductVariant
from domain.Shop import Shop
from domain.StockReservation import StockReservation
from domain.SupportCase import SupportCase
from domain.VariantStock import VariantStock
from domain.statuses import AccountStatus


def account(a: Account) -> Dict[str, Any]:
    staff = a.staffAccount if a.staffAccount and a.staffAccount.status == AccountStatus.ACTIVE else None
    return {"accountId": a.accountId, "email": a.email, "displayName": a.displayName, "phoneNumber": a.phoneNumber,
            "status": a.status, "customer": a.customer is not None, "seller": a.seller is not None,
            "role": staff.roleName if staff else None}


def shop(s: Optional[Shop]) -> Optional[Dict[str, Any]]:
    return s and {"shopId": s.shopId, "shopName": s.shopName, "status": s.status, "saleStatus": s.saleStatus,
                  "contactDetail": s.contactDetail, "pickupAddress": s.pickupAddress, "reviewReason": s.reviewReason,
                  "createdAt": s.createdAt, "canSell": s.canSell()}


def variant(v: ProductVariant) -> Dict[str, Any]:
    stock = v.variantStock
    return {"variantId": v.variantId, "sku": v.sku, "options": json.loads(v.optionValues or "{}"), "price": v.price,
            "active": v.isActive(), "available": stock.availableQuantity() if stock else 0}


def images(product: Product) -> List[str]:
    return json.loads(product.productRevision[0].imageReferences) if product.productRevision else []


def productCard(p: Product) -> Dict[str, Any]:
    offers = [v for v in map(variant, p.productVariant) if v["active"] and v["available"] > 0]
    prices = [v["price"] for v in offers]
    return {"productId": p.productId, "name": p.name, "kind": p.productKind, "shopId": p.shop.shopId,
            "shopName": p.shop.shopName, "category": p.category.name, "image": next(iter(images(p)), None),
            "fromPrice": min(prices, default=None), "priceVaries": len(set(prices)) > 1,
            "available": sum(v["available"] for v in offers), "fact": next(iter(p.specifications()[1:2]), "")}


def product(p: Product, reviews: List[ProductFeedback]) -> Dict[str, Any]:
    return {**productCard(p), **rating(reviews), "description": p.description, "images": images(p),
            "specifications": [line.split(": ", 1) for line in p.specifications()],
            "variants": [variant(v) for v in p.productVariant if v.isActive()],
            "reviews": [{"rating": r.rating, "comment": r.comment, "createdAt": r.createdAt} for r in reviews]}


def rating(reviews: List[ProductFeedback]) -> Dict[str, Any]:
    return {"rating": round(sum(r.rating for r in reviews) / len(reviews), 1) if reviews else None,
            "reviewCount": len(reviews)}


def searchResult(r: SearchResult, reviewsOf: Callable[[int], List[ProductFeedback]]) -> Dict[str, Any]:
    return {"status": r.status, "keywordFallback": r.keywordFallback,
            "products": [{**productCard(p), **rating(reviewsOf(p.productId))} for p in r.products]}


def cart(c: Cart) -> Dict[str, Any]:
    groups: Dict[int, Dict[str, Any]] = {}
    for item in c.items:
        v, p = item.productVariant, item.productVariant.product
        group = groups.setdefault(p.shop.shopId, {"shopId": p.shop.shopId, "shopName": p.shop.shopName, "items": []})
        free = v.variantStock.availableQuantity() if v.variantStock else 0
        saleable = v.isActive() and p.isSearchable()
        group["items"].append({"variantId": v.variantId, "productId": p.productId, "name": p.name, "sku": v.sku,
                               "options": json.loads(v.optionValues or "{}"), "price": v.price,
                               "quantity": item.quantity, "amount": item.lineAmount(), "available": free,
                               "image": next(iter(images(p)), None),
                               "problem": None if saleable and item.quantity <= free
                               else f"Only {free} available" if saleable and free else "Not available now"})
    for group in groups.values():
        group["subtotal"] = c.shopSubtotal(group["shopId"])
    return {"cartId": c.cartId, "count": sum(i.quantity for i in c.items), "groups": list(groups.values())}


def reservation(r: StockReservation) -> Dict[str, Any]:
    return {"checkoutRef": r.checkoutRef, "status": r.status, "createdAt": r.createdAt, "expiresAt": r.expriresAt, "total": r.totalMinor,
            "currency": r.currency, "shopName": r.shop.shopName,
            "items": [{"name": i.nameSnapshot, "options": json.loads(i.optionSnapshot or "{}"),
                       "quantity": i.quantity, "amount": i.lineAmount()} for i in r.reservationItem]}


def checkout(o: CheckoutOutcome) -> Dict[str, Any]:
    payment = o.payment
    return {**reservation(o.reservation), "orderCode": o.order.orderCode if o.order else None,
            "payment": payment and {"status": payment.status, "providerReference": payment.providerReference,
                                    "method": payment.method, "applied": payment.isApplied()}}


def order(o: Order, history: Optional[list] = None) -> Dict[str, Any]:
    return {"orderId": o.orderId, "orderCode": o.orderCode, "status": o.status, "createdAt": o.createdAt,
            "total": o.total, "shopName": o.shop.shopName, "address": o.addressSnapshot,
            "receiverName": o.receiverName, "receiverPhone": o.receiverPhone,
            "payment": o.payments and {"status": o.payments.status, "method": o.payments.method,
                                       "providerReference": o.payments.providerReference},
            "items": [{"orderItemId": i.orderItemId, "name": i.nameSnapshot, "sku": i.skuSnapshot,
                       "quantity": i.quantity, "price": i.unitPrice, "amount": i.lineAmount(),
                       "productId": i.productVariant.product.productId if i.productVariant else None,
                       "rating": i.productFeedback.rating if i.productFeedback else None} for i in o.items],
            "history": history}


def case(c: SupportCase, history: Optional[list] = None, orderHistory: Optional[list] = None) -> Dict[str, Any]:
    o = c.order
    return {"caseId": c.supportCaseId, "status": c.status, "reason": c.reason, "evidence": c.evidenceReference,
            "sellerResponse": c.sellerResponse, "decision": c.decision, "createdAt": c.createdAt,
            "order": {"orderId": o.orderId, "orderCode": o.orderCode, "status": o.status, "total": o.total,
                      "shopName": o.shop.shopName, "customerName": o.receiverName,
                      "receiverPhone": o.receiverPhone, "address": o.addressSnapshot, "createdAt": o.createdAt,
                      "payment": o.payments and {"status": o.payments.status, "method": o.payments.method,
                                                 "amount": o.payments.amount,
                                                 "providerReference": o.payments.providerReference},
                      "items": [{"name": i.nameSnapshot, "sku": i.skuSnapshot, "quantity": i.quantity,
                                 "amount": i.lineAmount()} for i in o.items], "history": orderHistory},
            "history": history}


def revision(r: ProductRevision) -> Dict[str, Any]:
    p = r.product
    return {"revisionId": r.revisionId, "version": r.version, "status": r.status, "submittedAt": r.submittedAt,
            "reviewReasons": r.reviewReasons, "reviewAt": r.reviewAt, "productId": p.productId,
            "kind": p.productKind, "shopName": p.shop.shopName, "published": bool(p.published), "currentName": p.name,
            "labels": {k: label for k, (label, _, _) in p.KIND_FIELDS.items()},
            "category": p.category.name if p.category else None, "facts": json.loads(r.proposedFacts),
            "variants": json.loads(r.variantChanges), "images": json.loads(r.imageReferences)}


def listing(p: Product) -> Dict[str, Any]:
    return {"productId": p.productId, "name": p.name, "kind": p.productKind, "published": bool(p.published),
            "revisions": [revision(r) for r in p.productRevision],
            "variants": [{**variant(v), "saleStatus": v.saleStatus} for v in p.productVariant]}


def stock(s: VariantStock) -> Dict[str, Any]:
    v = s.productVariant
    return {"variantId": v.variantId, "sku": v.sku, "name": v.product.name, "kind": v.product.productKind,
            "shopName": v.product.shop.shopName, "options": json.loads(v.optionValues or "{}"),
            "saleable": s.saleableQty, "held": s.heldQty, "committed": s.committedQty,
            "available": s.availableQuantity(), "updatedAt": s.updateAt}


def report(r: ReportResult) -> Dict[str, Any]:
    names = ("orderCount", "completedSales", "appliedPaymentTotal", "unappliedVerifiedTotal", "openCases",
             "ordersByStatus", "salesByShop", "salesByKind")
    return {**{n: getattr(r, n) for n in names}, "definitions": ReportResult.DEFINITIONS,
            "payments": [{"providerReference": p.providerReference, "amount": p.amount, "status": p.status,
                          "applied": p.isApplied(), "updatedAt": p.updatedAt} for p in r.payments],
            "pendingPayments": [{"providerReference": p.providerReference, "amount": p.stockReservation.totalMinor,
                                 "status": p.status, "applied": False, "updatedAt": p.updatedAt}
                                for p in r.pendingPayments],
            "lowAvailability": [stock(s) for s in r.lowAvailability]}
