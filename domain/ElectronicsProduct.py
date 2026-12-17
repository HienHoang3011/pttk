from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, List, Optional

from domain.Product import Product


@dataclass(eq=False)
class ElectronicsProduct(Product):
    brand: Optional[str] = None
    model: Optional[str] = None
    warrantyMonths: Optional[int] = None
    compatibility: Optional[str] = None

    KIND_FIELDS: ClassVar = {
        "brand": ("Brand", str, True),
        "model": ("Model", str, True),
        "warrantyMonths": ("Warranty (months)", int, False),
        "compatibility": ("Compatibility", str, False),
    }

    def specifications(self) -> List[str]:
        return self._facts(("Brand", self.brand, ""), ("Model", self.model, ""),
                           ("Warranty", self.warrantyMonths, " months"),
                           ("Compatibility", self.compatibility, ""))
