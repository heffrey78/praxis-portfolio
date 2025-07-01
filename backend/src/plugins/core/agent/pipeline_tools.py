"""Pipeline tools and exceptions for agent plugin."""

from typing import Any, Dict


class PipelineResumeException(Exception):
    """Exception to signal pipeline resumption with collected data."""

    def __init__(self, collected_data: Dict[str, Any], complete: bool = True) -> None:
        """Initialize the exception.

        Args:
            collected_data: Data collected by the agent
            complete: Whether agent task is complete
        """
        self.collected_data = collected_data
        self.complete = complete
        super().__init__("Pipeline resuming with collected data")
