from dataclasses import dataclass, field
from typing import List


@dataclass
class GuidanceAnswer:
    """status: Answered, Partial, Clarification, InformationLimit or PassagesOnly."""

    text: str
    sourceReferences: List[str] = field(default_factory=list)
    status: str = "InformationLimit"
