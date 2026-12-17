from dataclasses import dataclass
from typing import Optional


@dataclass
class SupportRequest:
    reason: str
    evidenceReference: Optional[str] = None
    cancellation: bool = False  # True for Request Order Cancellation (UC27)
