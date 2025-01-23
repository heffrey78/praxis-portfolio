from dataclasses import dataclass
from typing import List

@dataclass
class StepConfig:
    name: str
    plugin: str
    dependencies: List[str] = None
    critical: bool = True

    def __post_init__(self):
        if self.dependencies is None:
            self.dependencies = [] 