from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Optional

if TYPE_CHECKING:
    from domain.Product import Product


@dataclass(eq=False)
class Category:
    categoryId: Optional[int] = None
    slug: Optional[str] = None
    name: Optional[str] = None

    products: List[Product] = field(default_factory=list, repr=False)  # 0..*
