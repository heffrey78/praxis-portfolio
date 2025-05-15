import asyncio
import collections
import logging
from pathlib import Path
from typing import List, Tuple, Optional, Dict, Any, cast, Type

from src.plugins.plugin_base import PluginBase, get_model_fields
from src.core.context import PipelineContext
from .models import LogViewInput, LogViewOutput, LogViewConfig, BaseModel

# Define a placeholder for a more specific plugin execution error if available
# from src.core.errors import PluginExecutionError # Uncomment if such an error exists
class PluginExecutionError(Exception):
    """Custom exception for plugin execution errors."""
    pass

class LogViewPlugin(PluginBase):
    """Plugin to view the tail content of specified log files."""

    InputModel: Optional[Type[BaseModel]] = LogViewInput
    OutputModel: Optional[Type[BaseModel]] = LogViewOutput
    ConfigModel: Optional[Type[BaseModel]] = LogViewConfig

    NAME = "log_view"
    VERSION = "1.0.0"
    DESCRIPTION = "Reads the last N lines from a specified log file."

    def __init__(
        self,
        artifact_manager: Optional[Any] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ):
        super().__init__(artifact_manager, config, provider_manager)
        # Ensure self.cfg is recognized as LogViewConfig for type checking.
        if isinstance(self.cfg, LogViewConfig):
            self.typed_cfg: LogViewConfig = self.cfg
        elif isinstance(self.cfg, dict) and self.ConfigModel:
            # This path attempts to re-parse if super() left self.cfg as a dict.
            # This might happen if ConfigModel = None in super or parsing failed.
            # We ensure ConfigModel is not None before calling it.
            self.typed_cfg: LogViewConfig = self.ConfigModel(**self.cfg) # type: ignore
        else:
            # Fallback to default LogViewConfig if self.cfg is not a dict or ConfigModel is None
            self.typed_cfg: LogViewConfig = LogViewConfig()

    @staticmethod
    def _read_file_tail_sync(file_path: Path, num_lines: int) -> Tuple[List[str], int]:
        """Synchronously reads the last num_lines from a file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                tailed_lines = list(collections.deque(f, maxlen=num_lines))
            return tailed_lines, len(tailed_lines)
        except FileNotFoundError:
            raise FileNotFoundError(f"Log file not found: {file_path}")
        except PermissionError:
            raise PermissionError(f"Permission denied when reading log file: {file_path}")
        except IOError as e:
            raise IOError(f"IO error when reading log file {file_path}: {e}")

    async def run(self, context: PipelineContext) -> LogViewOutput:
        """Reads the tail of a specified log file."""
        if not self.InputModel:
            raise PluginExecutionError(f"{self.NAME} plugin InputModel not defined.")
        
        # Get Pydantic field info from InputModel
        input_model_type = cast(Type[LogViewInput], self.InputModel)
        # input_model_fields = get_model_fields(input_model_type)
        
        # log_file_name_field_info = input_model_fields.get('log_file_name')
        # tail_lines_field_info = input_model_fields.get('tail_lines')

        # log_file_name = context.get(log_file_name_field_info.alias if log_file_name_field_info and hasattr(log_file_name_field_info, 'alias') else 'log_file_name')
        log_file_name = context.get('log_file_name') # Simplified direct access
        
        tail_lines_default = 200 # Default from model
        tail_lines_str = context.get('tail_lines', str(tail_lines_default)) # Get as string
        try:
            tail_lines = int(tail_lines_str) # Convert to int
        except ValueError:
            self.logger.warning(f"Invalid value for tail_lines '{tail_lines_str}', using default {tail_lines_default}")
            tail_lines = tail_lines_default
        
        if not log_file_name:
            msg = "log_file_name is missing from the context."
            self.logger.error(msg)
            raise PluginExecutionError(msg)
        
        log_directory = self.typed_cfg.log_directory
        
        try:
            target_file_path = (Path(log_directory) / log_file_name).resolve()
        except Exception as e:
            msg = f"Error constructing path for log file '{log_file_name}' in directory '{log_directory}': {e}"
            self.logger.error(msg, exc_info=True)
            raise PluginExecutionError(msg)

        self.logger.info(f"Attempting to read last {tail_lines} lines from {target_file_path}")

        try:
            log_lines, lines_returned = await asyncio.to_thread(
                self._read_file_tail_sync, target_file_path, tail_lines
            )
            log_content = "".join(log_lines)
            self.logger.info(f"Successfully read {lines_returned} lines from {target_file_path}")
        except FileNotFoundError as e:
            self.logger.error(f"Log file not found: {target_file_path}", exc_info=True)
            raise PluginExecutionError(f"Log file not found: {target_file_path}. Details: {e}")
        except PermissionError as e:
            self.logger.error(f"Permission denied for log file: {target_file_path}", exc_info=True)
            raise PluginExecutionError(f"Permission denied for log file: {target_file_path}. Details: {e}")
        except IOError as e:
            self.logger.error(f"IOError reading log file: {target_file_path}", exc_info=True)
            raise PluginExecutionError(f"IOError reading log file: {target_file_path}. Details: {e}")
        except Exception as e:
            self.logger.error(f"Unexpected error reading log file {target_file_path}: {e}", exc_info=True)
            raise PluginExecutionError(f"An unexpected error occurred while reading {target_file_path}. Check logs for details.")

        if not self.OutputModel:
             raise PluginExecutionError(f"{self.NAME} plugin OutputModel not defined.")
        
        output_model_type = cast(Type[LogViewOutput], self.OutputModel)
        return output_model_type(
            log_content=log_content,
            file_path_accessed=str(target_file_path),
            lines_returned=lines_returned,
            log_file_name=log_file_name
        ) 