# Applying Directives: 1.1 Platform Thinking, 2.1 Start Simple, 3.1 Type Safety, 3.2 Error Handling, 4.1 Code-Level Documentation, 5. Review Standards
import json
import logging
from typing import Any

# Third-party imports
try:
    import jsonschema
    from jsonschema import ValidationError
except ImportError:
    raise ImportError("Please install jsonschema: pip install jsonschema")
from pydantic import ValidationError as PydanticValidationError  # Alias to avoid clash

# Local imports
from src.core.context import PipelineContext
from src.plugins.plugin_base import PluginBase

from .models import (
    DataExtractorConfig,
    DataExtractorInput,
    DataExtractorOutput,
    find_available_input_keys,
)

logger = logging.getLogger(__name__)


class DataExtractorPlugin(PluginBase):
    """Extracts structured data from text using an AI provider based on a JSON schema."""

    input = DataExtractorInput
    output = DataExtractorOutput
    ConfigModel = DataExtractorConfig  # type: ignore[assignment]

    NAME = "data_extractor"
    VERSION = "0.1.0"
    DESCRIPTION = "Extracts structured data from text based on a provided JSON schema using an LLM."

    def __init__(
        self,
        artifact_manager: Any | None = None,
        config: dict[str, Any] | None = None,
        provider_manager: Any | None = None,
    ) -> None:
        # Initialize base class first (may use raw config)
        super().__init__(artifact_manager, config, provider_manager)
        # PluginBase.__init__ has already tried to parse self.ConfigModel with the provided config.
        # If successful, self.cfg is DataExtractorConfig.
        # If not (e.g., config was empty or None), self.cfg is the raw config dict (or {}).

        if isinstance(self.cfg, dict) and self.cfg: # If PluginBase fell back to a non-empty raw dict
            if self.ConfigModel is not None: # Ensure ConfigModel is defined before calling
                try:
                    self.cfg = self.ConfigModel(**self.cfg)
                except PydanticValidationError as e:
                    detailed_errors = e.errors()
                    logger.error(
                        f"Configuration validation failed for {self.NAME} during specific init: {e}. Details: {detailed_errors}",
                        exc_info=True,
                    )
                    raise ValueError(
                        f"Invalid configuration for {self.NAME} during specific init: {e}. Detailed errors: {detailed_errors}"
                    ) from e
            else:
                # This case means self.cfg is a non-empty dict, but the plugin hasn't defined a ConfigModel.
                # PluginBase would have already assigned self.cfg = self._config (the raw dict).
                # No further action needed here for self.cfg, but log a warning.
                logger.warning(
                    f"Plugin {self.NAME} received a non-empty configuration dictionary, "
                    f"but does not have a ConfigModel defined. Using raw dictionary for configuration."
                )
        # If self.cfg is already an instance of self.ConfigModel (or a sub-model if inheritance is involved),
        # it means PluginBase successfully parsed it. No action needed.
        # If self.cfg is an empty dict, it means PluginBase attempted parsing with an empty config, failed (logged DEBUG),
        # and fell back to self.cfg = {}. We don't treat this as an error here to keep introspection quiet.
        # The assertion in the run() method will catch if a truly empty/invalid config is used at runtime if necessary.

    async def run(self, inputs: DataExtractorInput, context: PipelineContext) -> DataExtractorOutput:
        """Runs the data extraction process using the modern plugin pattern."""
        logger.info(f"Running {self.NAME} plugin v{self.VERSION}")

        # Now self.cfg is guaranteed to be DataExtractorConfig if __init__ succeeded
        # We can confidently use the type hint without runtime checks here.
        assert isinstance(self.cfg, DataExtractorConfig), \
            f"Plugin config is not of type DataExtractorConfig, got {type(self.cfg)}. This should not happen if __init__ succeeded."
        cfg: DataExtractorConfig = self.cfg

        # 2. Handle Mock Mode
        if cfg.mock_mode:
            logger.warning("Running in mock mode. Returning dummy data.")
            mock_data = self._generate_mock_data(cfg.extraction_schema)
            artifact_path = await context.save_artifact(
                cfg.output_artifact_filename, json.dumps(mock_data, indent=2), subdir="json"
            )
            context[cfg.output_context_key] = mock_data
            return DataExtractorOutput(extracted_data=mock_data, artifact_path=str(artifact_path))

        # 3. Find input text
        input_text = self._get_input_text(inputs, context, cfg)
        if not input_text:
            raise ValueError("Could not find suitable input text in context.")

        # 4. Get AI provider
        provider = context.get_provider()
        if not provider:
            raise ValueError("AI provider not configured or available in context.")

        # 5. Build the prompt
        prompt = self._build_extraction_prompt(input_text, cfg.extraction_schema)

        # Initialize chat_params before try block to avoid UnboundLocalError in exception handler
        chat_params: dict[str, Any] = {}

        # 6. Call AI provider
        try:
            logger.info("Calling AI provider for data extraction...")
            provider_config = cfg.provider_config or {}

            if not hasattr(provider, "chat"):
                raise NotImplementedError("Provider does not support the required 'chat' method.")

            # Prepare parameters for the chat call
            model_to_use = provider_config.get("model")  # Check config first

            if not model_to_use:
                # If not in config, try getting the model configured on the provider instance itself
                model_to_use = getattr(provider, "model", None)
                if model_to_use:
                    logger.debug(
                        f"Using model '{model_to_use}' configured on the provider instance."
                    )
                else:
                    # If provider has no specific model attribute, raise error
                    raise ValueError(
                        "AI model must be specified either in plugin's provider_config "
                        "or the selected provider must have a default model configured."
                    )

            chat_params["model"] = model_to_use

            # Add other provider_config params (e.g., temperature) excluding model
            other_params = {k: v for k, v in provider_config.items() if k != "model"}
            chat_params.update(other_params)

            # Attempt to enable JSON mode
            try:
                chat_params["response_format"] = {"type": "json_object"}
                logger.info("Attempting to set response_format for JSON mode.")
            except Exception:
                logger.warning(
                    "Provider might not support setting response_format directly.", exc_info=True
                )
                chat_params.pop("response_format", None)

            messages = [
                {
                    "role": "system",
                    "content": "You are a helpful assistant designed to extract structured information from text and output it as a valid JSON object matching the provided schema. Output ONLY the JSON object, nothing else.",
                },
                {"role": "user", "content": prompt},
            ]

            logger.debug(
                f"Calling provider.chat with messages: {messages} and params: {chat_params}"
            )
            response = await provider.chat(messages=messages, **chat_params)

            # Log the raw response for debugging
            logger.debug(f"Raw response from provider.chat: {json.dumps(response, indent=2)}")

            # Extract the JSON string - Adjusted based on actual provider response structure
            if not response or not isinstance(response, dict) or "content" not in response:
                raise ValueError(
                    "Invalid or unexpected response structure received from provider.chat "
                    f"(expected dict with 'content'): {response}"
                )

            llm_output_str = response["content"].strip()

            logger.debug(f"Extracted LLM Output String: {llm_output_str}")

        except Exception as e:
            logger.error(f"Error calling AI provider: {e}", exc_info=True)
            # Log the specific params attempted (now chat_params is guaranteed to exist)
            logger.error(f"Provider call failed with params: {chat_params}")
            raise RuntimeError(f"Failed to get response from AI provider: {e}") from e

        # 7. Parse and Validate JSON Output
        try:
            # Strip potential markdown code fences if LLM didn't follow instructions perfectly
            if llm_output_str.startswith("```json\n"):
                llm_output_str = llm_output_str[len("```json\n") :]
            if llm_output_str.endswith("\n```"):
                llm_output_str = llm_output_str[: -len("\n```")]

            extracted_data = json.loads(llm_output_str)
        except json.JSONDecodeError as e:
            logger.error(f"LLM output was not valid JSON: {llm_output_str}", exc_info=True)
            # Optional: Add retry logic here with a modified prompt asking for valid JSON
            raise RuntimeError(
                f"LLM output could not be parsed as JSON: {e}. Raw output: {llm_output_str}"
            ) from e

        try:
            logger.info("Validating extracted data against schema...")
            jsonschema.validate(instance=extracted_data, schema=cfg.extraction_schema)
            logger.info("Schema validation successful.")
        except ValidationError as e:
            logger.error(
                f"Extracted data failed schema validation: {e.message}\n"
                f"Schema: {json.dumps(cfg.extraction_schema, indent=2)}\n"
                f"Data: {json.dumps(extracted_data, indent=2)}",
                exc_info=True,
            )
            # Optional: Add retry logic here with a prompt emphasizing schema adherence
            raise RuntimeError(
                f"Extracted data failed schema validation: {e.message}. Raw LLM output: {llm_output_str}"
            ) from e

        # 8. Save artifact and update context
        logger.info(f"Saving extracted data to artifact: {cfg.output_artifact_filename}")
        artifact_path = await context.save_artifact(
            cfg.output_artifact_filename, json.dumps(extracted_data, indent=2), subdir="json"
        )

        logger.info(f"Updating context key '{cfg.output_context_key}'")
        context[cfg.output_context_key] = extracted_data  # Store the Python dict
        context["extracted_data"] = extracted_data

        # --- Enhancement: Extract direct list if schema suggests it ---
        # Check if the schema is an object with one required property which is an array.
        # If so, assume the user wants the list itself in the output context key.
        schema_props = cfg.extraction_schema.get("properties", {})
        schema_required = cfg.extraction_schema.get("required", [])
        if (
            cfg.extraction_schema.get("type") == "object"
            and len(schema_required) == 1
            and len(schema_props) == 1
            and schema_required[0] in schema_props
            and schema_props[schema_required[0]].get("type") == "array"
            and schema_required[0] in extracted_data  # Make sure the key exists in the result
        ):
            list_key = schema_required[0]
            direct_list = extracted_data.get(list_key)
            if isinstance(direct_list, list):
                logger.info(
                    f"Schema indicates direct list output. Updating '{cfg.output_context_key}' "
                    f"with the list from key '{list_key}'."
                )
                context[cfg.output_context_key] = direct_list  # Overwrite with the list itself
            else:
                logger.warning(
                    f"Schema suggested direct list output from key '{list_key}', "
                    f"but the extracted data was not a list: {type(direct_list)}"
                )
        # --- End Enhancement ---

        # 9. Return output
        return DataExtractorOutput(extracted_data=extracted_data, artifact_path=str(artifact_path))

    def _get_input_text(self, inputs: DataExtractorInput, context: PipelineContext, cfg: DataExtractorConfig) -> str | None:
        """Retrieves the input text from inputs or context based on configuration."""
        # 1. First try to use any available inputs fields
        if inputs.content:
            return inputs.content
        if inputs.transcript:
            return inputs.transcript
        if inputs.article_text:
            return inputs.article_text
        
        # 2. Fall back to specific context key if configured
        input_key_to_use = None
        if cfg.input_context_key:
            if cfg.input_context_key in context:
                logger.info(
                    f"Using input text from configured context key: '{cfg.input_context_key}'"
                )
                input_key_to_use = cfg.input_context_key
            else:
                logger.warning(
                    f"Specified input_context_key '{cfg.input_context_key}' not found in context. "
                    f"Will search based on standard input types."
                )

        if not input_key_to_use:
            # Search based on input types if specific key not provided or not found
            context_keys = set(context._data.keys())  # Accessing internal _data
            # Access input_types using Pydantic v2 syntax, with checks for existence
            input_types = []
            if self.input and hasattr(self.input, "model_config"):
                model_config = self.input.model_config  # Get the attribute
                # Check not None *and* is dict before using .get()
                if model_config is not None and isinstance(model_config, dict):
                    # Directly chain .get() calls after the checks
                    json_extra = model_config.get("json_schema_extra", {})
                    if isinstance(json_extra, dict):  # Add inner check for robustness/linter
                        input_types = json_extra.get("input_types", [])

            available_keys = find_available_input_keys(context_keys, input_types)
            if not available_keys:
                logger.error(
                    f"No suitable input keys found in context. Available: {list(context_keys)}. Expected: {input_types}"
                )
                return None
            input_key_to_use = available_keys[0]
            logger.info(f"Using input text from discovered context key: '{input_key_to_use}'")

        # Fetch the actual text content
        input_text = context.get(input_key_to_use)
        if not isinstance(input_text, str):
            logger.warning(
                f"Value in context key '{input_key_to_use}' is not a string (type: {type(input_text)}). Attempting to use anyway."
            )
            # Attempt to convert to string, or handle downstream if needed.
            try:
                return str(input_text)
            except Exception:
                logger.error(
                    f"Could not convert context value for key '{input_key_to_use}' to string."
                )
                return None
        return input_text

    def _build_extraction_prompt(self, text: str, schema: dict[str, Any]) -> str:
        """Constructs the prompt for the LLM."""
        schema_str = json.dumps(schema, indent=2)  # Pretty print for LLM readability

        # Adding a simple few-shot example
        example_input = "Assign the login failure ticket (medium priority) to Charles."
        example_schema_for_prompt = {
            "type": "object",
            "properties": {
                "priority": {"type": "string", "enum": ["High", "Medium", "Low"]},
                "assignee": {"type": "string"},
                "summary": {"type": "string"},  # Example schema simplified for prompt clarity
            },
            "required": ["priority", "summary"],
        }
        example_output = json.dumps(
            {  # Output as a JSON string within the prompt
                "priority": "Medium",
                "assignee": "Charles",
                "summary": "login failure ticket",
            }
        )

        prompt = f"""Extract structured information from the text below based *exactly* on the provided JSON schema.
Your output MUST be ONLY a single, valid JSON object conforming to the schema.
Do not include any explanatory text, markdown formatting, or anything else outside the JSON object.

If an optional field (not listed in the schema's 'required' array) cannot be found in the text, omit it from the JSON object.
If a required field cannot be confidently determined from the text, make a best guess or use a placeholder like "unknown" if appropriate for the field type, but ensure the field is present to satisfy the schema.

Example:
Input Text: "{example_input}"
Schema:
```json
{json.dumps(example_schema_for_prompt, indent=2)}
```
Output JSON:
{example_output}

---
Now, perform the extraction for the following:

JSON Schema:
```json
{schema_str}
```

Text to analyze:
---
{text}
---

Valid JSON Output:
"""
        logger.debug(f"Generated Extraction Prompt:\n{prompt}")
        return prompt

    def _generate_mock_data(self, schema: dict[str, Any]) -> dict[str, Any]:
        """Generates simple mock data based on schema types (for testing)."""
        mock_data = {}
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
                # Generate mock array items based on item schema if available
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
