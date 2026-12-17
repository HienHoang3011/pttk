from dataclasses import dataclass, field
from typing import Dict, List

from domain.Payment import Payment
from domain.VariantStock import VariantStock


@dataclass
class ReportResult:
    orderCount: int = 0
    completedSales: float = 0.0
    appliedPaymentTotal: float = 0.0
    unappliedVerifiedTotal: float = 0.0
    openCases: int = 0
    pendingPayments: List[Payment] = field(default_factory=list)
    ordersByStatus: Dict[str, int] = field(default_factory=dict)
    salesByShop: Dict[str, float] = field(default_factory=dict)
    salesByKind: Dict[str, float] = field(default_factory=dict)
    payments: List[Payment] = field(default_factory=list)
    lowAvailability: List[VariantStock] = field(default_factory=list)

    DEFINITIONS = {
        "orderCount": "Distinct orders confirmed in the period, in any later status.",
        "completedSales": "Agreed line amounts of those orders whose status is Completed.",
        "appliedPaymentTotal": "Verified payments received in the period and applied to an order.",
        "unappliedVerifiedTotal": "Verified payments received in the period but not applied: late, "
                                  "duplicate or with a different amount.",
        "pendingPayments": "Payment attempts started in the period that have no final result yet.",
        "openCases": "Purchase cases of those orders that have no decision yet.",
        "lowAvailability": "Active variants whose free quantity is below the threshold now.",
    }
