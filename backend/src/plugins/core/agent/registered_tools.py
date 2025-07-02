"""Registered tools for agent pipeline execution.

This module registers standard tools that agents can use within pipelines.
"""

import logging
from typing import Any, Dict, Optional

from src.core.tool_registry import register_tool
from src.plugins.core.agent.pipeline_tools import PipelineResumeException

logger = logging.getLogger(__name__)


@register_tool(
    id="resume_pipeline",
    name="Resume Pipeline",
    description=(
        "Resume the suspended pipeline with collected data. "
        "Call this when you have gathered all required information "
        "and want to continue the pipeline execution."
    ),
    schema={
        "type": "object",
        "properties": {
            "collected_data": {
                "type": "object",
                "description": "Data collected during the conversation",
                "additionalProperties": True,
            },
            "message": {
                "type": "string",
                "description": "Optional message about the resumption",
            },
        },
        "required": ["collected_data"],
        "additionalProperties": False,
    },
    category="pipeline",
    tags=["control", "resume"],
)
async def resume_pipeline(
    ctx: Any,  # RunContext from agents library  # noqa: ARG001
    collected_data: Optional[Dict[str, Any]] = None,
    message: Optional[str] = None,
) -> Dict[str, Any]:
    """Resume the pipeline with collected data.

    Args:
        ctx: The run context (unused but required by tool interface)
        collected_data: Data collected during the conversation
        message: Optional message about the resumption

    Returns:
        Confirmation of pipeline resumption

    Raises:
        PipelineResumeException: To signal pipeline resumption
    """
    logger.info("🚀 RESUME PIPELINE TOOL INVOKED")
    logger.info(f"Collected data: {collected_data}")
    logger.info(f"Message: {message}")

    # Raise the exception to signal pipeline resumption
    raise PipelineResumeException(collected_data=collected_data or {}, complete=True)


@register_tool(
    id="collect_user_input",
    name="Collect User Input",
    description="Collect a specific piece of information from the user",
    schema={
        "type": "object",
        "properties": {
            "field_name": {
                "type": "string",
                "description": "Name of the field being collected",
            },
            "prompt": {"type": "string", "description": "Prompt to show the user"},
            "validation": {
                "type": "object",
                "description": "Optional validation rules",
                "properties": {
                    "type": {"type": "string"},
                    "pattern": {"type": "string"},
                    "min_length": {"type": "integer"},
                    "max_length": {"type": "integer"},
                },
            },
        },
        "required": ["field_name", "prompt"],
    },
    category="interaction",
    tags=["input", "validation"],
)
async def collect_user_input(
    ctx: Any,  # noqa: ARG001
    field_name: str,
    prompt: str,
    validation: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Collect and validate user input.

    This is a placeholder for a more sophisticated input collection tool.
    In practice, this would integrate with the conversation flow.
    """
    # This would typically interact with the conversation context
    # For now, just return a structure indicating what was requested
    return {
        "status": "input_requested",
        "field": field_name,
        "prompt": prompt,
        "validation": validation,
    }


# Initialize all tools when module is imported
def init_agent_tools() -> None:
    """Initialize all agent tools in the registry."""
    logger.info("Initialized agent pipeline tools")
