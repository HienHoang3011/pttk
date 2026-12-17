from __future__ import annotations

import json
from dataclasses import asdict
from typing import Optional

from application.service.CheckoutRequest import CheckoutRequest
from application.service.timing import shift, utcNow
from domain.errors import RuleViolation
from infrastructure.Database import Database


class CheckoutContextStore:
    """Durable checkout context keyed by checkoutRef.

    It carries the accepted delivery details across the provider callback without changing the
    Chapter 4 schema or sending those details to the provider. The staged request is immutable.
    """

    ORPHAN_DAYS = 1

    def __init__(self, database: Database) -> None:
        self._database = database

    def stage(self, checkoutRef: str, request: CheckoutRequest) -> None:
        # One transaction locks both files in the same order as every other writer.
        self._database.transaction(lambda: self._stage(checkoutRef, request))

    def _stage(self, checkoutRef: str, request: CheckoutRequest) -> None:
        now = utcNow()
        self._database.execute(  # personal data of checkouts that never created a hold
            "DELETE FROM evidence.CheckoutContext WHERE stagedAt < ? AND checkoutRef NOT IN "
            "(SELECT checkoutRef FROM main.StockReservation)", (shift(now, days=-self.ORPHAN_DAYS),))
        text = json.dumps(asdict(request), sort_keys=True, ensure_ascii=False)
        self._database.execute("INSERT INTO evidence.CheckoutContext (checkoutRef, request, stagedAt) "
                               "VALUES (?, ?, ?) ON CONFLICT (checkoutRef) DO NOTHING", (checkoutRef, text, now))
        if self.findAccepted(checkoutRef) != request:
            raise RuleViolation("This checkout reference was already used with other details.")

    def findAccepted(self, checkoutRef: str) -> Optional[CheckoutRequest]:
        row = self._database.queryOne("SELECT request FROM evidence.CheckoutContext WHERE checkoutRef = ?",
                                      (checkoutRef,))
        return CheckoutRequest(**json.loads(row["request"])) if row else None
