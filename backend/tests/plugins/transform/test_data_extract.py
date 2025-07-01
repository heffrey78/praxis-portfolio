"""Tests for data extraction plugin."""

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.core.context import PipelineContext
from src.core.errors import PluginError
from src.plugins.transform.data_extract.models import (
    DataExtractConfig,
    DataExtractInput,
)
from src.plugins.transform.data_extract.plugin import DataExtractPlugin


@pytest.fixture()
def mock_context():
    """Create mock pipeline context."""
    context = MagicMock(spec=PipelineContext)
    context.save_artifact = MagicMock(return_value="artifacts/extracted_data.json")
    return context


@pytest.fixture()
def mock_provider():
    """Create mock AI provider."""
    provider = AsyncMock()
    provider.chat = AsyncMock()
    return provider


@pytest.fixture()
def sample_schema():
    """Sample extraction schema."""
    return {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "age": {"type": "integer"},
            "email": {"type": "string"},
            "skills": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["name", "email"],
    }


class TestDataExtractPlugin:
    """Test data extraction plugin."""

    async def test_mock_mode(self, mock_context, sample_schema):
        """Test extraction in mock mode."""
        plugin = DataExtractPlugin(
            config={"extraction_schema": sample_schema, "mock_mode": True}
        )

        inputs = DataExtractInput(content="Some text")
        output = await plugin.run(inputs, mock_context)

        assert "name" in output.extracted_data
        assert "email" in output.extracted_data
        assert output.extracted_data["name"] == "mock_name"
        assert output.extracted_data["email"] == "mock_email"
        assert output.extracted_data["age"] == 123
        assert output.extracted_data["skills"] == ["mock_item_1", "mock_item_2"]
        assert output.artifact_path == "artifacts/extracted_data.json"

    async def test_extraction_with_ai_provider(
        self, mock_context, mock_provider, sample_schema
    ):
        """Test extraction using AI provider."""
        # Mock provider response
        mock_provider.chat.return_value = {
            "content": json.dumps(
                {
                    "name": "John Doe",
                    "email": "john@example.com",
                    "age": 30,
                    "skills": ["Python", "JavaScript"],
                }
            )
        }

        plugin = DataExtractPlugin(config={"extraction_schema": sample_schema})

        # Override get_provider to return mock
        plugin.get_provider = AsyncMock(return_value=mock_provider)

        inputs = DataExtractInput(
            content="John Doe is 30 years old. His email is john@example.com. He knows Python and JavaScript."
        )
        output = await plugin.run(inputs, mock_context)

        assert output.extracted_data["name"] == "John Doe"
        assert output.extracted_data["email"] == "john@example.com"
        assert output.extracted_data["age"] == 30
        assert output.extracted_data["skills"] == ["Python", "JavaScript"]

        # Verify provider was called correctly
        mock_provider.chat.assert_called_once()
        call_args = mock_provider.chat.call_args
        messages = call_args.kwargs["messages"]
        assert len(messages) == 2
        assert messages[0]["role"] == "system"
        assert messages[1]["role"] == "user"
        assert "JSON Schema" in messages[1]["content"]

    async def test_text_field_fallback(self, mock_context, mock_provider):
        """Test using text field when content is not provided."""
        mock_provider.chat.return_value = {"content": '{"value": "extracted"}'}

        plugin = DataExtractPlugin(
            config={
                "extraction_schema": {
                    "type": "object",
                    "properties": {"value": {"type": "string"}},
                }
            }
        )
        plugin.get_provider = AsyncMock(return_value=mock_provider)

        # Use text field instead of content
        inputs = DataExtractInput(text="Text from text field")
        await plugin.run(inputs, mock_context)

        # Verify text field was used
        call_content = mock_provider.chat.call_args.kwargs["messages"][1]["content"]
        assert "Text from text field" in call_content

    async def test_json_cleaning(self, mock_context, mock_provider):
        """Test cleaning of markdown-formatted JSON responses."""
        # Provider returns markdown-formatted JSON
        mock_provider.chat.return_value = {
            "content": '```json\n{"name": "Test User", "value": 123}\n```'
        }

        plugin = DataExtractPlugin(
            config={
                "extraction_schema": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "value": {"type": "integer"},
                    },
                }
            }
        )
        plugin.get_provider = AsyncMock(return_value=mock_provider)

        inputs = DataExtractInput(content="Test content")
        output = await plugin.run(inputs, mock_context)

        assert output.extracted_data["name"] == "Test User"
        assert output.extracted_data["value"] == 123

    async def test_invalid_json_response(self, mock_context, mock_provider):
        """Test handling of invalid JSON from provider."""
        mock_provider.chat.return_value = {"content": "This is not JSON"}

        plugin = DataExtractPlugin(
            config={
                "extraction_schema": {
                    "type": "object",
                    "properties": {"value": {"type": "string"}},
                }
            }
        )
        plugin.get_provider = AsyncMock(return_value=mock_provider)

        inputs = DataExtractInput(content="Test content")

        with pytest.raises(PluginError, match="LLM output was not valid JSON"):
            await plugin.run(inputs, mock_context)

    async def test_no_input_text_error(self, mock_context, mock_provider):
        """Test error when no input text is found."""
        plugin = DataExtractPlugin(
            config={
                "extraction_schema": {
                    "type": "object",
                    "properties": {"value": {"type": "string"}},
                }
            }
        )
        plugin.get_provider = AsyncMock(return_value=mock_provider)

        inputs = DataExtractInput()  # No input provided

        with pytest.raises(PluginError, match="No input text found"):
            await plugin.run(inputs, mock_context)

    async def test_provider_error_handling(self, mock_context, mock_provider):
        """Test handling of provider errors."""
        mock_provider.chat.side_effect = Exception("Provider connection failed")

        plugin = DataExtractPlugin(
            config={
                "extraction_schema": {
                    "type": "object",
                    "properties": {"value": {"type": "string"}},
                }
            }
        )
        plugin.get_provider = AsyncMock(return_value=mock_provider)

        inputs = DataExtractInput(content="Test content")

        with pytest.raises(
            PluginError, match="Failed to get response from AI provider"
        ):
            await plugin.run(inputs, mock_context)

    async def test_provider_config_passthrough(self, mock_context, mock_provider):
        """Test provider configuration is passed through."""
        mock_provider.chat.return_value = {"content": '{"value": "test"}'}

        plugin = DataExtractPlugin(
            config={
                "extraction_schema": {
                    "type": "object",
                    "properties": {"value": {"type": "string"}},
                },
                "provider_config": {
                    "temperature": 0.7,
                    "max_tokens": 1000,
                    "model": "gpt-4",
                },
            }
        )
        plugin.get_provider = AsyncMock(return_value=mock_provider)

        inputs = DataExtractInput(content="Test content")
        await plugin.run(inputs, mock_context)

        # Verify provider config was passed
        call_kwargs = mock_provider.chat.call_args.kwargs
        assert call_kwargs["temperature"] == 0.7
        assert call_kwargs["max_tokens"] == 1000
        assert call_kwargs["model"] == "gpt-4"
        assert call_kwargs["response_format"] == {"type": "json_object"}

    async def test_context_update(self, mock_context, mock_provider):
        """Test that extracted data is saved to context."""
        mock_provider.chat.return_value = {"content": '{"key": "value"}'}

        plugin = DataExtractPlugin(
            config={
                "extraction_schema": {
                    "type": "object",
                    "properties": {"key": {"type": "string"}},
                }
            }
        )
        plugin.get_provider = AsyncMock(return_value=mock_provider)

        inputs = DataExtractInput(content="Test")
        await plugin.run(inputs, mock_context)

        # Verify context was updated using dictionary-style access
        mock_context.__setitem__.assert_called_once_with(
            "extracted_data", {"key": "value"}
        )

    async def test_custom_output_filename(self, mock_context, mock_provider):
        """Test using custom output filename."""
        mock_provider.chat.return_value = {"content": '{"data": "test"}'}

        plugin = DataExtractPlugin(
            config={
                "extraction_schema": {
                    "type": "object",
                    "properties": {"data": {"type": "string"}},
                },
                "output_artifact_filename": "custom_output.json",
            }
        )
        plugin.get_provider = AsyncMock(return_value=mock_provider)

        inputs = DataExtractInput(content="Test")
        await plugin.run(inputs, mock_context)

        # Verify custom filename was used
        mock_context.save_artifact.assert_called_with(
            "custom_output.json", '{\n  "data": "test"\n}'
        )

    async def test_schema_without_type_object(self):
        """Test schema validation warns about missing type: object."""
        schema = {"properties": {"name": {"type": "string"}}}

        # Should log warning but still work
        config = DataExtractConfig(extraction_schema=schema)
        assert "properties" in config.extraction_schema
