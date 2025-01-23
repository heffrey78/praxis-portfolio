from dataclasses import dataclass
from typing import List

@dataclass
class StepConfig:
    name: str
    plugin: str
    depends_on: List[str] = None
    critical: bool = True

    def __post_init__(self):
        if self.depends_on is None:
            self.depends_on = []
