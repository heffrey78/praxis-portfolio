import logging
from typing import Any, Dict, Optional

from pydantic import BaseModel

from src.core.context import PipelineContext
from src.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)


class TestFailureInput(BaseModel):
    """Input model for test failure plugin."""

    should_fail: bool = False
    message: str = "Test plugin executed"


class TestFailureOutput(BaseModel):
    """Output model for test failure plugin."""

    test_result: str


class TestFailurePlugin(PluginBase):
    """Simple plugin that can be configured to fail for testing purposes."""

    InputModel = TestFailureInput
    OutputModel = TestFailureOutput

    NAME = "test_failure"
    VERSION = "1.0.0"
    DESCRIPTION = "Test plugin that can be configured to fail"

    def __init__(
        self,
        artifact_manager: Optional[Any] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None,
    ) -> None:
        super().__init__(artifact_manager, config, provider_manager)

    async def run(self, context: PipelineContext) -> TestFailureOutput:
        """Run the test and optionally fail."""
        # Get inputs from config
        should_fail = self.get_config("should_fail", False)
        message = self.get_config("message", "Test plugin executed")

        logger.info(f"Test plugin running: {message}")
        logger.info(f"Test plugin should_fail: {should_fail}")

        if should_fail:
            logger.error("Test plugin configured to fail")
            raise RuntimeError("Test plugin failure")

        # Success case
        return TestFailureOutput(test_result=f"Success: {message}")
