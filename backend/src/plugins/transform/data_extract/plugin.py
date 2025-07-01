"""Data extraction plugin for extracting structured data from text using AI."""

import json
import logging
from typing import Any, Dict, Union, cast, overload

from src.core.context import PipelineContext
from src.core.errors import PluginError
from src.plugins.plugin_base import PluginBase
from src.plugins.transform.data_extract.models import (
    DataExtractConfig,
    DataExtractInput,
    DataExtractOutput,
)

logger = logging.getLogger(__name__)


class DataExtractPlugin(PluginBase):
    """Extract structured data from text using an AI provider based on a JSON schema."""

    InputModel = DataExtractInput
    OutputModel = DataExtractOutput
    ConfigModel = DataExtractConfig

    @overload
    async def run(self, context: PipelineContext) -> DataExtractOutput: ...

    @overload
    async def run(
        self, inputs: DataExtractInput, context: PipelineContext
    ) -> DataExtractOutput: ...

    async def run(
        self,
        *args: Union[PipelineContext, DataExtractInput],
        **kwargs: Any,
    ) -> DataExtractOutput:
        """Extract structured data from text using AI provider.

        Supports two calling patterns:
        1. run(context) - standard pattern where inputs come from context
        2. run(inputs, context) - used by PluginToolAdapter for agent tools
        """
        # Handle both signatures
        if len(args) == 1:
            # Standard pattern: run(context)
            context = cast(PipelineContext, args[0])
            # Get inputs from context
            content = context.get("content")
            text = context.get("text")
        elif len(args) == 2:
            # Tool adapter pattern: run(inputs, context)
            inputs = cast(DataExtractInput, args[0])
            context = cast(PipelineContext, args[1])
            # Get input text from inputs object
            content = inputs.content
            text = inputs.text
        else:
            # Handle kwargs for compatibility
            if "context" in kwargs and "inputs" in kwargs:
                inputs = cast(DataExtractInput, kwargs["inputs"])
                context = cast(PipelineContext, kwargs["context"])
                content = inputs.content
                text = inputs.text
            elif "context" in kwargs:
                context = cast(PipelineContext, kwargs["context"])
                content = context.get("content")
                text = context.get("text")
            else:
                raise ValueError("Invalid arguments to run method")

        # Cast config to the proper type since we know it's validated
        config = cast(DataExtractConfig, self.config)

        logger.info("Running data extraction plugin")

        # Get input text - simple priority: content, then text, then error
        input_text = content or text
        if not input_text:
            raise PluginError(
                "No input text found. Provide either 'content' or 'text' field."
            )

        # Handle mock mode
        if config.mock_mode:
            logger.warning("Running in mock mode. Returning dummy data.")
            mock_data = self._generate_mock_data(config.extraction_schema)
            artifact_path = context.save_artifact(
                config.output_artifact_filename, json.dumps(mock_data, indent=2)
            )
            return DataExtractOutput(
                extracted_data=mock_data, artifact_path=str(artifact_path)
            )

        logger.debug(f"Input text length: {len(input_text)} characters")

        # Get AI provider
        provider = await self.get_provider(context)

        # Build the extraction prompt
        prompt = self._build_extraction_prompt(input_text, config.extraction_schema)

        # Prepare messages
        messages = [
            {
                "role": "system",
                "content": "You are a helpful assistant designed to extract structured information from text "
                "and output it as a valid JSON object matching the provided schema. "
                "Output ONLY the JSON object, nothing else.",
            },
            {"role": "user", "content": prompt},
        ]

        # Prepare provider parameters
        provider_params = config.provider_config or {}

        # Try to set response format for JSON mode if not already set
        if "response_format" not in provider_params:
            try:
                provider_params["response_format"] = {"type": "json_object"}
                logger.info("Attempting to set response_format for JSON mode.")
            except Exception:
                logger.warning("Provider might not support response_format parameter.")
                provider_params.pop("response_format", None)

        try:
            logger.info("Calling AI provider for data extraction...")
            response = await provider.chat(messages=messages, **provider_params)

            # Extract content from response
            if isinstance(response, dict) and "content" in response:
                llm_output = response["content"]
            elif isinstance(response, str):
                llm_output = response
            else:
                raise ValueError(
                    f"Unexpected response format from provider: {type(response)}"
                )

            logger.debug(f"LLM response: {llm_output[:200]}...")

        except Exception as e:
            logger.error(f"Error calling AI provider: {e}")
            raise PluginError(f"Failed to get response from AI provider: {e}") from e

        # Parse and validate JSON output
        try:
            # Clean up potential markdown formatting
            llm_output = llm_output.strip()
            if llm_output.startswith("```json"):
                llm_output = llm_output[7:]  # Remove ```json
                if llm_output.endswith("```"):
                    llm_output = llm_output[:-3]  # Remove ```
                llm_output = llm_output.strip()

            extracted_data = json.loads(llm_output)

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM output as JSON: {llm_output}")
            raise PluginError(f"LLM output was not valid JSON: {e}") from e

        # Save artifact
        artifact_path = context.save_artifact(
            config.output_artifact_filename, json.dumps(extracted_data, indent=2)
        )

        # Update context with extracted data
        context["extracted_data"] = extracted_data

        return DataExtractOutput(
            extracted_data=extracted_data, artifact_path=str(artifact_path)
        )

    def _build_extraction_prompt(self, text: str, schema: Dict[str, Any]) -> str:
        """Build the extraction prompt for the LLM."""
        schema_str = json.dumps(schema, indent=2)

        prompt = f"""Extract structured information from the text below based on the provided JSON schema.
Your output MUST be ONLY a valid JSON object conforming to the schema.

JSON Schema:
```json
{schema_str}
```

Text to analyze:
---
{text}
---

Output the extracted data as a valid JSON object:"""

        return prompt

    def _generate_mock_data(self, schema: Dict[str, Any]) -> Dict[str, Any]:
        """Generate mock data based on schema."""
        mock_data: Dict[str, Any] = {}
        properties = schema.get("properties", {})

        for key, prop_schema in properties.items():
            prop_type = prop_schema.get("type")

            if prop_type == "string":
                mock_data[key] = f"mock_{key}"
            elif prop_type == "number":
                mock_data[key] = 1.23
            elif prop_type == "integer":
                mock_data[key] = 123
            elif prop_type == "boolean":
                mock_data[key] = True
            elif prop_type == "array":
                items_schema = prop_schema.get("items", {})
                item_type = items_schema.get("type")
                if item_type == "string":
                    mock_data[key] = ["mock_item_1", "mock_item_2"]
                elif item_type == "number":
                    mock_data[key] = [1.1, 2.2]
                elif item_type == "integer":
                    mock_data[key] = [1, 2]
                else:
                    mock_data[key] = [{"mock_array_obj": "value"}]
            elif prop_type == "object":
                mock_data[key] = {"mock_sub_key": "mock_sub_value"}
            else:
                mock_data[key] = None

        return mock_data
