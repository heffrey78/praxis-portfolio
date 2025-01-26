from dataclasses import dataclass
from typing import List

@dataclass
class StepConfig:
    name: str
    plugin: str
    depends_on: List[str] = None
    critical: bool = True
    fail_on_error: bool = None

    def __post_init__(self):
        if self.depends_on is None:
            self.depends_on = []
        if self.fail_on_error is None:
            self.fail_on_error = self.critical
