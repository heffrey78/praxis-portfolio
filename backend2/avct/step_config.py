from dataclasses import dataclass, field
from typing import List

@dataclass
class StepConfig:
    name: str
    plugin: str
    depends_on: List[str] = field(default_factory=list)
    critical: bool = True  # By default, all steps are critical
