from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from typing import Optional
from urllib.parse import urlencode

from application.service.timing import utcNow
from domain.statuses import PaymentStatus
from infrastructure.PaymentSession import PaymentSession
from infrastructure.VerifiedPaymentResult import VerifiedPaymentResult


class PaymentGateway:
    """Adapter for the external Payment Provider.

    The bundled provider is a sandbox page. A real provider replaces this class and the sandbox
    without changing PaymentService or CheckoutService (NFR07).
    """

    def __init__(self, secret: str, providerUrl: str = "/sandbox-provider") -> None:
        self._secret = secret.encode()
        self._providerUrl = providerUrl

    def createSession(self, checkoutRef: str, amount: float, currency: str, method: str) -> PaymentSession:
        reference = "PAY-" + uuid.uuid4().hex[:16].upper()
        request = {"checkoutRef": checkoutRef, "providerReference": reference, "amount": f"{amount:.0f}",
                   "currency": currency, "method": method}
        request["signature"] = self.sign(json.dumps(request, sort_keys=True))
        return PaymentSession(checkoutRef, reference, f"{self._providerUrl}?{urlencode(request)}")

    def verifyResult(self, payload: str, signature: str) -> Optional[VerifiedPaymentResult]:
        """Return None when the signature or the message is not authentic."""
        if not hmac.compare_digest(self.sign(payload).encode(), (signature or "").encode()):
            return None
        try:
            data = json.loads(payload)
            result = VerifiedPaymentResult(
                checkoutRef=str(data["checkoutRef"]), providerReference=str(data["providerReference"]),
                amount=float(data["amount"]), currency=str(data["currency"]), status=str(data["status"]),
                verifiedAt=utcNow())
        except (ValueError, KeyError, TypeError):
            return None
        known = (PaymentStatus.APPROVED, PaymentStatus.DECLINED, PaymentStatus.PENDING)
        return result if result.status in known else None

    def sign(self, message: str) -> str:
        return hmac.new(self._secret, message.encode(), hashlib.sha256).hexdigest()
