from dataclasses import dataclass
from typing import Optional

from domain.Order import Order
from domain.Payment import Payment
from domain.StockReservation import StockReservation


@dataclass
class CheckoutOutcome:
    """status is the reservation status. order exists only after confirmation."""

    checkoutRef: str
    status: str
    order: Optional[Order] = None
    payment: Optional[Payment] = None
    reservation: Optional[StockReservation] = None
