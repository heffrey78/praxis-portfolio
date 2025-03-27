from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, field
from pathlib import Path

@dataclass
class StructureConfig:
    """Configuration for code structure extraction."""
    root_dir: Union[str, Path]
    output_dir: Union[str, Path]
    exclude_dirs: List[str] = field(
        default_factory=lambda: ["__pycache__", ".git", ".pytest_cache", ".venv"]
    )

@dataclass
class StructureResult:
    """Result of code structure extraction."""
    uml_file: str
    json_file: str
    metadata: Dict[str, Any] = field(default_factory=dict) 