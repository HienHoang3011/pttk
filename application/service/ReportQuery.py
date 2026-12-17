from dataclasses import dataclass
from typing import Optional


@dataclass
class ReportQuery:
    """Dates are inclusive calendar days in UTC, written as YYYY-MM-DD."""

    fromDate: str
    toDate: str
    shopId: Optional[int] = None
    productKind: Optional[str] = None
    lowStockThreshold: int = 5
