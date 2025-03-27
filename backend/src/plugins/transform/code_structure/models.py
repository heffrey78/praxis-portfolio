from typing import Dict, Any, List, Optional, Union
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict

class CodeStructureInput(BaseModel):
    """Input for code structure extraction."""
    root_dir: Union[str, Path] = Field(
        ...,
        description="Root directory to analyze",
        examples=["/path/to/codebase"]
    )
    output_dir: Union[str, Path] = Field(
        ...,
        description="Directory to save output files",
        examples=["/path/to/output"]
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "directory",
            "compatible_with": ["directory_path", "file_path"]
        }
    )

class CodeStructureOutput(BaseModel):
    """Output from code structure extraction."""
    uml_file: str = Field(
        ...,
        description="Path to the generated PlantUML file"
    )
    json_file: str = Field(
        ...,
        description="Path to the generated JSON structure file"
    )
    
    model_config = ConfigDict(
        json_schema_extra={
            "semantic_type": "file_paths",
            "compatible_with": ["file_path", "uml", "json"]
        }
    )

class CodeStructureConfig(BaseModel):
    """Configuration for code structure plugin."""
    exclude_dirs: List[str] = Field(
        default=["__pycache__", ".git", ".pytest_cache", ".venv"],
        description="List of directories to exclude from analysis"
    )
    mock_mode: bool = Field(
        default=False,
        description="Use mock data instead of real analysis"
    ) 