import asyncio
import collections
import logging
from pathlib import Path
from typing import List, Tuple, Optional, Dict, Any, cast, Type

from src.plugins.plugin_base import PluginBase, get_model_fields
from src.core.context import PipelineContext
from src.core.errors import PluginExecutionError # Use centralized error
from .models import LogViewInput, LogViewOutput, LogViewConfig, BaseModel

# Define a placeholder for a more specific plugin execution error if available
# from src.core.errors import PluginExecutionError # Uncomment if such an error exists
# class PluginExecutionError(Exception): # Remove local definition
#     """Custom exception for plugin execution errors."""
#     pass

class LogViewPlugin(PluginBase):
    """A plugin to retrieve and view the tail content of specified log files.

    This plugin reads the last N lines from a configured log file, providing
    a way to quickly inspect recent log activity. It uses Pydantic models for
    input, output, and configuration, ensuring clear data contracts.
    """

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
        """Initializes the LogViewPlugin.

        Args:
            artifact_manager: Optional manager for handling artifacts.
            config: Optional dictionary containing plugin-specific configuration.
                    Expected to conform to LogViewConfig.
            provider_manager: Optional manager for AI service providers (not used by this plugin).
        """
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
        """Synchronously reads the last `num_lines` from a file.

        Uses `collections.deque` for efficient tail reading.

        Args:
            file_path: The absolute path to the file to read.
            num_lines: The maximum number of lines to retrieve from the end of the file.

        Returns:
            A tuple containing:
                - A list of strings, where each string is a line from the file tail.
                - An integer representing the actual number of lines returned (can be
                  less than `num_lines` if the file is shorter).

        Raises:
            FileNotFoundError: If the specified `file_path` does not exist.
            PermissionError: If there are insufficient permissions to read the file.
            IOError: For other input/output errors during file reading.
        """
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
        """Reads the tail of a specified log file based on input and configuration.

        Retrieves `log_file_name` and `tail_lines` from the context (respecting
        Pydantic aliases and defaults). Constructs the full log file path using the
        `log_directory` from plugin configuration. Performs security checks to prevent
        path traversal and then reads the tail of the file asynchronously.

        Args:
            context: The pipeline context containing input parameters like
                     `log_file_name` and `tail_lines`.

        Returns:
            A LogViewOutput Pydantic model instance containing the log content,
            path accessed, lines returned, and original log file name.

        Raises:
            PluginExecutionError: If InputModel or OutputModel are not defined, if
                                  required parameters are missing, if path construction
                                  or validation fails (including security checks), or
                                  if any file I/O errors occur during reading.
        """
        if not self.InputModel:
            raise PluginExecutionError(f"{self.NAME} plugin InputModel not defined.")
        
        input_model_type = cast(Type[LogViewInput], self.InputModel)
        input_model_fields = get_model_fields(input_model_type)
        
        log_file_name_field_info = input_model_fields.get('log_file_name')
        tail_lines_field_info = input_model_fields.get('tail_lines')

        log_file_name_key = 'log_file_name'
        if log_file_name_field_info:
            # Pydantic v2 uses .alias, v1 uses .alias or .name
            log_file_name_key = getattr(log_file_name_field_info, 'alias', None) or log_file_name_key
            if hasattr(log_file_name_field_info, 'name'): # Pydantic v1 specific
                 log_file_name_key = getattr(log_file_name_field_info, 'alias', log_file_name_field_info.name)


        tail_lines_key = 'tail_lines'
        if tail_lines_field_info:
            tail_lines_key = getattr(tail_lines_field_info, 'alias', None) or tail_lines_key
            if hasattr(tail_lines_field_info, 'name'): # Pydantic v1 specific
                 tail_lines_key = getattr(tail_lines_field_info, 'alias', tail_lines_field_info.name)
        
        log_file_name = context.get(log_file_name_key)
        
        # Get default from model if available, otherwise hardcode
        tail_lines_default = 200 
        if tail_lines_field_info:
            # Pydantic v2: field_info.default, Pydantic v1: field.default
            default_val = getattr(tail_lines_field_info, 'default', None) # V2
            if default_val is None and hasattr(tail_lines_field_info, 'field_info'): # V1
                 default_val = getattr(tail_lines_field_info.field_info, 'default', tail_lines_default)
            if default_val is not None: # Check for PydanticUndefined
                from pydantic_core import PydanticUndefined
                if default_val is not PydanticUndefined:
                    tail_lines_default = default_val
        
        tail_lines_str = context.get(tail_lines_key, str(tail_lines_default))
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
            # workspace_root should ideally be injected or reliably determined.
            # For now, let's assume Path.cwd() is the workspace root in typical execution scenarios.
            # A more robust solution would involve getting this from a global config or context.
            workspace_root = Path.cwd() 
            base_log_dir = (workspace_root / log_directory).resolve()
            
            # Construct the path without resolving yet, to prevent .. from escaping during initial join
            raw_target_file_path = base_log_dir / log_file_name
            target_file_path = raw_target_file_path.resolve()

            # Security check: Ensure the resolved path is still within the intended base_log_dir
            if not str(target_file_path).startswith(str(base_log_dir)):
                msg = f"Security risk: Attempt to access file outside of designated log directory. Path: {target_file_path}"
                self.logger.error(msg)
                raise PluginExecutionError(msg)

        except Exception as e:
            msg = f"Error constructing or validating path for log file '{log_file_name}' in directory '{log_directory}': {e}"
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