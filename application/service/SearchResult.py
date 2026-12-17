from dataclasses import dataclass, field
from typing import List

from domain.Product import Product


@dataclass
class SearchResult:
    """status separates a valid empty result from an unavailable search source."""

    OK = "Ok"
    NO_MATCH = "NoMatch"
    NO_EXACT_MATCH = "NoExactMatch"
    UNAVAILABLE = "Unavailable"

    products: List[Product] = field(default_factory=list)
    status: str = NO_MATCH
    keywordFallback: bool = False
