"""Command handler for artifact operations."""

from typing import Dict, List, Optional
from pathlib import Path
import json
import logging
from datetime import datetime
from .commands import ArtifactCommand, CommandStatus, ArtifactOperation
from .middleware import ArtifactMiddleware, create_middleware_handler, MiddlewareError
from functools import partial

logger = logging.getLogger(__name__)

class ArtifactCommandHandler:
    """Handles execution of artifact commands and maintains command history.
    
    This class coordinates the execution of artifact commands through
    a middleware chain and maintains a history of all executed commands.
    """

    def __init__(self, base_dir: Path):
        """Initialize the command handler.
        
        Args:
            base_dir: Base directory for storing artifacts
        """
        self.base_dir = base_dir
        self.middleware = ArtifactMiddleware()
        self.command_history: List[ArtifactCommand] = []
        
        # Set up default middleware handlers
        self.setup_default_handlers()

    def setup_default_handlers(self) -> None:
        """Set up the default middleware handlers."""
        self.middleware.use(self._validate_command_handler)
        self.middleware.use(self._prepare_directories_handler)
        self.middleware.use(self._save_to_disk_handler)
        self.middleware.use(self._record_command_handler)

    @create_middleware_handler("validate_command")
    async def _validate_command_handler(self, command: ArtifactCommand) -> Optional[ArtifactCommand]:
        """Validate the command before execution."""
        if not command.task_id or not command.filename:
            raise ValueError("Command must have task_id and filename")
        return command.with_status(CommandStatus.IN_PROGRESS)

    @create_middleware_handler("prepare_directories")
    async def _prepare_directories_handler(self, command: ArtifactCommand) -> Optional[ArtifactCommand]:
        """Prepare necessary directories."""
        task_dir = self.base_dir / command.task_id
        if command.subdir:
            task_dir = task_dir / command.subdir
        task_dir.mkdir(parents=True, exist_ok=True)
        return command

    @create_middleware_handler("save_to_disk")
    async def _save_to_disk_handler(self, command: ArtifactCommand) -> Optional[ArtifactCommand]:
        """Save artifact content to disk."""
        try:
            file_path = self._get_artifact_path(command)
            
            if isinstance(command.content, (dict, list)):
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(command.content, f, indent=2)
            elif isinstance(command.content, str):
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(command.content)
            elif isinstance(command.content, bytes):
                with open(file_path, 'wb') as f:
                    f.write(command.content)
            else:
                raise ValueError(f"Unsupported content type: {type(command.content)}")
                
            return command.with_status(CommandStatus.COMPLETED)
            
        except Exception as e:
            return command.with_status(CommandStatus.FAILED, str(e))

    @create_middleware_handler("record_command")
    async def _record_command_handler(self, command: ArtifactCommand) -> Optional[ArtifactCommand]:
        """Record the command in history."""
        self.command_history.append(command)
        return command

    def _get_artifact_path(self, command: ArtifactCommand) -> Path:
        """Get the full path for an artifact."""
        path = self.base_dir / command.task_id
        if command.subdir:
            path = path / command.subdir
        return path / command.filename

    async def execute(self, command: ArtifactCommand) -> Optional[ArtifactCommand]:
        """Execute a command through the middleware chain.
        
        Args:
            command: Command to execute
            
        Returns:
            Processed command or None if chain was terminated
            
        Raises:
            Exception: If command execution fails
        """
        try:
            result = await self.middleware.execute(command)
            if result is None:
                return command.with_status(CommandStatus.FAILED, "Command execution terminated")
            return result
        except MiddlewareError as e:
            logger.error(f"Failed to execute command {command.id}: {str(e)}")
            return command.with_status(CommandStatus.FAILED, str(e))
        except Exception as e:
            logger.error(f"Unexpected error executing command {command.id}: {str(e)}")
            return command.with_status(CommandStatus.FAILED, f"Unexpected error: {str(e)}")

    def get_task_artifacts(self, task_id: str) -> List[ArtifactCommand]:
        """Get all artifact commands for a specific task.
        
        Args:
            task_id: ID of the task
            
        Returns:
            List of commands for the task
        """
        return [cmd for cmd in self.command_history if cmd.task_id == task_id] 