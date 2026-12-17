from dataclasses import dataclass


@dataclass
class VerifiedPaymentResult:
    """Built by the gateway adapter only after it validated the provider evidence."""

    checkoutRef: str
    providerReference: str
    amount: float
    currency: str
    status: str
    verifiedAt: str
