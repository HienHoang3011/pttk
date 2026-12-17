from dataclasses import dataclass


@dataclass
class PaymentSession:
    """Provider-hosted payment session. Card data is handled by the provider."""

    checkoutRef: str
    providerReference: str
    redirectUrl: str
