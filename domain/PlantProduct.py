from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, List, Optional

from domain.Product import Product


@dataclass(eq=False)
class PlantProduct(Product):
    plantType: Optional[str] = None
    lighRequirement: Optional[str] = None  # spelled as in the class diagram
    waterFrequency: Optional[str] = None
    careLevel: Optional[str] = None
    expectedHeight: Optional[float] = None

    KIND_FIELDS: ClassVar = {
        "plantType": ("Plant type", str, True),
        "lighRequirement": ("Light requirement", str, True),
        "waterFrequency": ("Watering", str, True),
        "careLevel": ("Care level", str, True),
        "expectedHeight": ("Expected height (cm)", float, False),
    }

    def specifications(self) -> List[str]:
        return self._facts(("Plant type", self.plantType, ""),
                           ("Light requirement", self.lighRequirement, ""),
                           ("Watering", self.waterFrequency, ""),
                           ("Care level", self.careLevel, ""),
                           ("Expected height", self.expectedHeight, " cm"))
