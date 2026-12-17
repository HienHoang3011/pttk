from dataclasses import dataclass
from typing import Optional


@dataclass
class CheckoutRequest:
    """What the customer accepted. requestReference identifies one attempt, so a retry is safe."""

    cartId: int
    shopId: int
    requestReference: str
    expectedTotal: float
    address: Optional[str] = None
    receiverName: Optional[str] = None
    receiverPhone: Optional[str] = None
