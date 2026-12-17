from __future__ import annotations

import hmac
import json
from typing import Dict, Tuple

from domain.errors import RuleViolation
from domain.statuses import PaymentStatus
from infrastructure.PaymentGateway import PaymentGateway


class SandboxPaymentProvider:
    """Stands in for the external provider during a demonstration. No money moves.

    It reads the signed request from the redirect address, so it keeps no state of its own.
    """

    OUTCOMES = ("approve", "decline", "pending", "wrong-amount")

    def __init__(self, gateway: PaymentGateway) -> None:
        self._gateway = gateway

    def readRequest(self, query: Dict[str, str]) -> Dict[str, str]:
        request = {k: query.get(k, "") for k in ("checkoutRef", "providerReference", "amount", "currency", "method")}
        expected = self._gateway.sign(json.dumps(request, sort_keys=True))
        if not hmac.compare_digest(expected.encode(), query.get("signature", "").encode()):
            raise RuleViolation("The payment request is not authentic.")
        return request

    def respond(self, query: Dict[str, str], outcome: str) -> Tuple[str, str]:
        """Return the callback payload and its signature."""
        request = self.readRequest(query)
        if outcome not in self.OUTCOMES:
            raise RuleViolation("Unknown sandbox outcome.")
        status = {"decline": PaymentStatus.DECLINED, "pending": PaymentStatus.PENDING}.get(
            outcome, PaymentStatus.APPROVED)
        amount = float(request["amount"]) - (1 if outcome == "wrong-amount" else 0)
        payload = json.dumps({"checkoutRef": request["checkoutRef"], "amount": amount, "status": status,
                              "providerReference": request["providerReference"], "currency": request["currency"]})
        return payload, self._gateway.sign(payload)
