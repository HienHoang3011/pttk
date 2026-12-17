from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class ParsedQuery:
    """Search terms and the filters chosen by the customer.

    kindFilters uses attribute names of the product kind. A "min" or "max" prefix sets a
    numeric limit, for example maxWidthCm.
    """

    keywords: List[str] = field(default_factory=list)
    categoryId: Optional[int] = None
    productKind: Optional[str] = None
    minPrice: Optional[float] = None
    maxPrice: Optional[float] = None
    kindFilters: Dict[str, str] = field(default_factory=dict)
    shopId: Optional[int] = None
