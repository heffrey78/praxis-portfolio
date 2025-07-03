"""Adapter to use Praxis plugins as OpenAI function tools in agent conversations."""

import json
import logging
from typing import Any, Dict, Optional, Type

from agents.run_context import RunContextWrapper
from agents.tool import FunctionTool

from src.core.context import PipelineContext
from src.core.step_registry import StepRegistry
from src.plugins.plugin_base import PluginBase

logger = logging.getLogger(__name__)


class PluginToolAdapter:
    """Adapts Praxis plugins to be used as OpenAI function tools."""

    def __init__(self, plugin_registry: StepRegistry) -> None:
        """Initialize the adapter with a plugin registry."""
        self._plugin_registry = plugin_registry
        self._plugin_cache: Dict[str, PluginBase] = {}

    def create_tool_from_plugin(
        self,
        plugin_name: str,
        config: Optional[Dict[str, Any]] = None,
        name_override: Optional[str] = None,
        description_override: Optional[str] = None,
    ) -> FunctionTool:
        """Create an OpenAI function tool from a Praxis plugin.

        Args:
            plugin_name: Name of the plugin to adapt
            config: Configuration for the plugin (e.g., extraction_schema for data_extract)
            name_override: Optional name override for the tool
            description_override: Optional description override for the tool

        Returns:
            FunctionTool that can be used in agent conversations
        """
        # Get the plugin info from registry
        plugin_info = self._plugin_registry._plugin_info.get(plugin_name)
        if not plugin_info:
            raise ValueError(f"Plugin '{plugin_name}' not found in registry")

        plugin_class = plugin_info.plugin_class

        # Create a wrapped function that adapts the plugin interface
        async def plugin_tool_wrapper(
            ctx: RunContextWrapper[Any], params_json: str
        ) -> Any:
            """Wrapper function that executes the plugin."""
            logger.info(f"🔧 TOOL INVOKED: {tool_name} with params: {params_json}")

            # Parse the JSON parameters
            try:
                kwargs = json.loads(params_json) if params_json else {}
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse params_json: {e}")
                return {"error": f"Invalid JSON parameters: {e}"}
            # For data_extract plugin, we need to handle the special case where
            # the agent passes the full conversation as text
            if plugin_name == "data_extract" and "collected_data" in kwargs:
                # Convert collected_data dict to text format for extraction
                collected_data = kwargs.pop("collected_data", {})
                text_parts = []
                for key, value in collected_data.items():
                    text_parts.append(f"{key}: {value}")
                kwargs["text"] = "\n".join(text_parts)

            # Create a minimal pipeline context for the plugin
            pipeline_context = self._create_minimal_context(ctx)

            # Instantiate the plugin with config if provided
            plugin_instance = plugin_class(config=config)

            # Create input model from kwargs
            input_model = None
            if plugin_instance.InputModel is not None:
                try:
                    input_model = plugin_instance.InputModel(**kwargs)
                except Exception as e:
                    logger.error(
                        f"Failed to create input model for plugin '{plugin_name}': {e}"
                    )
                    logger.error(f"Kwargs: {kwargs}")
                    raise

            try:
                # Add input data to context if input model exists
                if input_model is not None:
                    pipeline_context["inputs"] = input_model.model_dump()
                else:
                    # If no input model, add kwargs directly
                    pipeline_context["inputs"] = kwargs

                # Execute the plugin
                logger.info(
                    f"Executing plugin '{plugin_name}' as tool with config: {config}"
                )
                output = await plugin_instance.run(pipeline_context)

                # Convert output to dict for agent consumption
                if hasattr(output, "model_dump"):
                    result = output.model_dump()
                elif hasattr(output, "dict"):
                    result = output.dict()
                else:
                    result = {"result": str(output)}

                # For data_extract, also return the extracted data directly
                if plugin_name == "data_extract" and "extracted_data" in result:
                    result["message"] = "Successfully extracted the data"

                return result

            except Exception as e:
                logger.error(f"Error executing plugin '{plugin_name}': {e}")
                return {"error": str(e)}

        # Create tool name and description
        tool_name = name_override or plugin_name

        # Build description from plugin metadata
        if description_override:
            tool_description = description_override
        else:
            # Try to get description from plugin docstring or class
            plugin_doc = plugin_class.__doc__ or f"Execute the {plugin_name} plugin"
            tool_description = plugin_doc.strip()

        # Get parameter schema
        param_schema = self._get_plugin_parameter_schema(plugin_class)

        # Create the function tool with correct signature
        logger.info(f"Creating FunctionTool '{tool_name}' with schema: {param_schema}")

        # Ensure schema has additionalProperties: false as required by OpenAI
        if param_schema and param_schema.get("type") == "object":
            param_schema["additionalProperties"] = False
        elif not param_schema:
            param_schema = {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            }

        return FunctionTool(
            name=tool_name,
            description=tool_description,
            params_json_schema=param_schema,
            on_invoke_tool=plugin_tool_wrapper,
            strict_json_schema=False,  # Allow more flexible schema matching
        )

    def _create_minimal_context(self, ctx: RunContextWrapper[Any]) -> PipelineContext:
        """Create a minimal pipeline context for plugin execution."""
        import tempfile
        from pathlib import Path
        from uuid import uuid4

        from src.core.artifact_manager import ArtifactManager
        from src.core.context import PipelineContext

        # Create a minimal task
        task_id = str(uuid4())

        # Create a temporary directory for artifacts
        temp_dir = Path(tempfile.mkdtemp(prefix="agent_tool_"))
        artifact_manager = ArtifactManager(str(temp_dir))

        # Create context with actual artifact manager
        context = PipelineContext(task_id=task_id, artifact_manager=artifact_manager)

        # Ensure artifacts directory exists
        context.artifacts_dir.mkdir(parents=True, exist_ok=True)

        return context

    def _get_plugin_parameter_schema(
        self, plugin_class: Type[PluginBase]
    ) -> Dict[str, Any]:
        """Extract parameter schema from plugin's input model."""
        try:
            # For data_extract plugin, provide a simplified schema
            if (
                hasattr(plugin_class, "__name__")
                and "DataExtract" in plugin_class.__name__
            ):
                return {
                    "type": "object",
                    "properties": {
                        "text": {
                            "type": "string",
                            "description": "Text containing the information to extract",
                        }
                    },
                    "required": ["text"],
                    "additionalProperties": False,
                }

            # For other plugins, extract from model
            input_model = plugin_class.InputModel
            if input_model is not None:
                if hasattr(input_model, "model_json_schema"):
                    schema = input_model.model_json_schema()
                    # Ensure schema has required field
                    if schema.get("type") == "object" and "required" not in schema:
                        schema["required"] = list(schema.get("properties", {}).keys())
                    return schema
                if hasattr(input_model, "schema"):
                    schema = input_model.schema()
                    # Ensure schema has required field
                    if schema.get("type") == "object" and "required" not in schema:
                        schema["required"] = list(schema.get("properties", {}).keys())
                    return schema
        except Exception as e:
            logger.warning(f"Could not extract parameter schema: {e}")
        return {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False,
        }


class PipelineResumeToolAdapter:
    """Special adapter for the pipeline resume tool.

    IMPORTANT BUSINESS LOGIC: Pipeline Control Mechanism

    This adapter creates a special tool that allows agents running within pipelines
    to signal when they've completed their task and want to pass control back to
    the pipeline. This is a CRITICAL infrastructure component because:

    1. Pipelines suspend when they encounter an interactive agent step
    2. Agents need a mechanism to indicate they've collected required data
    3. The pipeline needs to receive any data collected during the conversation
    4. Without this tool, interactive agents would have no way to resume pipeline execution

    The 'resume_pipeline' tool is automatically injected into ALL agents running
    in pipeline contexts because it's not an optional feature - it's the fundamental
    mechanism that enables multi-turn agent conversations within pipelines.

    When an agent calls this tool:
    - It signals that the agent has completed its task
    - Any collected data is packaged for the pipeline
    - The pipeline resumes execution from the suspended state
    - Subsequent pipeline steps can access the collected data
    """

    @staticmethod
    def create_resume_tool(agent_context: Optional[Any] = None) -> FunctionTool:
        """Create a tool that signals pipeline resumption.

        This tool is the bridge between agent conversations and pipeline execution.
        It's automatically available to all agents in pipeline contexts.

        Args:
            agent_context: Optional agent context containing data schema
        """

        async def resume_pipeline(
            ctx: RunContextWrapper[Any],  # noqa: ARG001
            collected_data: Optional[Dict[str, Any]] = None,
            message: Optional[str] = None,
        ) -> Dict[str, Any]:
            """Resume the pipeline with collected data.

            Args:
                ctx: The run context
                collected_data: Data collected during the conversation (optional)
                message: Optional message about the resumption

            Returns:
                Confirmation of pipeline resumption
            """
            # This tool being called signals that the agent wants to resume the pipeline
            # The agent plugin will check for this in the conversation history
            result: Dict[str, Any] = {
                "status": "pipeline_resume_requested",
                "message": message
                or "Pipeline will continue with the current conversation state",
            }

            if collected_data:
                result["collected_data"] = collected_data

            return result

        # Create resume tool wrapper that matches FunctionTool signature
        async def resume_pipeline_wrapper(
            _ctx: RunContextWrapper[Any], params_json: str
        ) -> Any:
            """Wrapper that calls resume_pipeline with parsed parameters."""
            logger.info(f"🚀 RESUME PIPELINE TOOL INVOKED with params: {params_json}")

            try:
                params = json.loads(params_json) if params_json else {}
            except json.JSONDecodeError:
                params = {}

            collected_data = params.get("collected_data", {})

            # Validate against schema if available
            if (
                agent_context
                and hasattr(agent_context, "data_schema")
                and agent_context.data_schema
            ):
                try:
                    # Validate the collected data against the schema
                    validated_data = agent_context.data_schema(**collected_data)
                    # Convert back to dict for pipeline usage
                    collected_data = validated_data.model_dump()
                    logger.info(
                        f"Validated collected data against schema: {collected_data}"
                    )
                except Exception as e:
                    logger.error(f"Data validation failed: {e}")
                    # Still continue with unvalidated data but log the error
                    logger.warning("Continuing with unvalidated data")

            # Import here to avoid circular imports
            from src.plugins.core.agent.pipeline_tools import PipelineResumeException

            logger.info(f"Raising PipelineResumeException with data: {collected_data}")

            # Raise the exception to signal pipeline resumption
            raise PipelineResumeException(collected_data=collected_data, complete=True)

        # Build the collected_data schema based on the agent's data schema
        collected_data_schema = {
            "type": "object",
            "description": "Data collected during the conversation",
            "properties": {},
            "additionalProperties": True,
        }

        # If we have a data schema, use it to define the structure
        if (
            agent_context
            and hasattr(agent_context, "data_schema")
            and agent_context.data_schema
        ):
            try:
                # Get the JSON schema from the Pydantic model
                schema_json = agent_context.data_schema.model_json_schema()
                if "properties" in schema_json:
                    collected_data_schema["properties"] = schema_json["properties"]
                    collected_data_schema["required"] = schema_json.get("required", [])
                    # Be more strict when we have a schema
                    collected_data_schema["additionalProperties"] = False
            except Exception as e:
                logger.warning(f"Could not extract schema properties: {e}")

        # Simplify the tool schema when we have structured data extraction
        if (
            agent_context
            and hasattr(agent_context, "data_schema")
            and agent_context.data_schema
        ):
            # When we have a schema, we'll extract data automatically
            params_schema = {
                "type": "object",
                "properties": {
                    "message": {
                        "type": "string",
                        "description": "Confirmation message that all required data has been collected",
                    },
                },
                "required": ["message"],
                "additionalProperties": False,
            }
            description = (
                "Signal that you have collected all required information from the user. "
                "The data will be automatically extracted from the conversation."
            )
        else:
            # Legacy mode - agent must provide the data
            params_schema = {
                "type": "object",
                "properties": {
                    "collected_data": collected_data_schema,
                    "message": {
                        "type": "string",
                        "description": "Optional message about the resumption",
                    },
                },
                "required": ["collected_data", "message"],
                "additionalProperties": False,
            }
            description = (
                "Resume the suspended pipeline with collected data. "
                "Call this when you have gathered all required information "
                "and want to continue the pipeline execution."
            )

        return FunctionTool(
            name="resume_pipeline",
            description=description,
            params_json_schema=params_schema,
            on_invoke_tool=resume_pipeline_wrapper,
            strict_json_schema=True,
        )
