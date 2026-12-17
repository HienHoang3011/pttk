from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, List, Optional

from domain.Product import Product


@dataclass(eq=False)
class FurnitureProduct(Product):
    material: Optional[str] = None
    widthCm: Optional[int] = None
    depthCm: Optional[int] = None
    heightCm: Optional[float] = None
    weightKg: Optional[float] = None
    assemblyRequired: Optional[bool] = None
    finish: Optional[str] = None
    assemblyRequirements: Optional[str] = None

    KIND_FIELDS: ClassVar = {
        "material": ("Material", str, True),
        "widthCm": ("Width (cm)", int, False),
        "depthCm": ("Depth (cm)", int, False),
        "heightCm": ("Height (cm)", float, False),
        "weightKg": ("Weight (kg)", float, False),
        "assemblyRequired": ("Assembly required", bool, False),
        "finish": ("Finish", str, True),
        "assemblyRequirements": ("Assembly details", str, False),
    }

    def specifications(self) -> List[str]:
        return self._facts(("Material", self.material, ""), ("Width", self.widthCm, " cm"),
                           ("Depth", self.depthCm, " cm"), ("Height", self.heightCm, " cm"),
                           ("Weight", self.weightKg, " kg"), ("Finish", self.finish, ""),
                           ("Assembly required", self.assemblyRequired, ""),
                           ("Assembly details", self.assemblyRequirements, ""))
