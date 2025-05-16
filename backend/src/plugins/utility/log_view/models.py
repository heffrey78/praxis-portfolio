from typing import Literal
from pydantic import BaseModel, Field

class LogViewInput(BaseModel):
    """Defines the input parameters for the LogViewPlugin."""
    log_file_name: Literal["api.log", "backend.log", "mcp.log"] = Field(
        ..., 
        description="Name of the log file to view (must be one of the allowed names)."
    )
    tail_lines: int = Field(
        200, 
        description="Number of lines to retrieve from the end of the log file.",
        gt=0  # Ensures tail_lines is positive
    )

class LogViewOutput(BaseModel):
    """Defines the output data structure for the LogViewPlugin."""
    log_content: str = Field(..., description="The requested content from the log file.")
    file_path_accessed: str = Field(..., description="The absolute path of the log file that was accessed.")
    lines_returned: int = Field(..., description="Number of lines actually returned from the log file.")
    log_file_name: str = Field(..., description="The name of the log file processed, as provided in input.")

class LogViewConfig(BaseModel):
    """Defines the configuration parameters for the LogViewPlugin."""
    log_directory: str = Field(
        "logs", 
        description="Directory where log files are stored, relative to the workspace root."
    ) 