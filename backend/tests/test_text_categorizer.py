import pytest
from unittest.mock import Mock, patch, AsyncMock
from src.plugins.transform.text_categorizer import TextCategorizerPlugin
from src.core.context import PipelineContext

@pytest.fixture
def mock_provider():
    provider = Mock()
    provider.chat = AsyncMock()
    return provider

@pytest.fixture
def mock_artifact_manager():
    manager = Mock()
    manager.save_artifact = AsyncMock()
    return manager

@pytest.fixture
def context(mock_provider, mock_artifact_manager):
    context = PipelineContext(task_id="test_task", artifact_manager=mock_artifact_manager)
    context.set_provider(mock_provider)
    return context

@pytest.fixture
def plugin():
    return TextCategorizerPlugin()

def test_plugin_initialization(plugin):
    """Test plugin initialization and attributes."""
    assert plugin.requirements == ["transcript"]
    assert "text_categories" in plugin.outputs
    assert "category_confidence_scores" in plugin.outputs
    assert "text" in plugin.INPUT_TYPES
    assert "categories" in plugin.OUTPUT_TYPES
    assert "confidence_scores" in plugin.OUTPUT_TYPES

def test_build_categorization_prompt(plugin):
    """Test prompt building."""
    text = "Sample text for analysis"
    prompt = plugin._build_categorization_prompt(text)
    
    # Verify prompt contains key elements
    assert "Sample text for analysis" in prompt
    assert "informational" in prompt
    assert "confidence score between 0 and 1" in prompt
    assert "JSON" in prompt

def test_parse_categorization_response(plugin):
    """Test response parsing."""
    mock_response = Mock()
    mock_response.choices = [
        Mock(
            message=Mock(
                content='{"informational": 0.8, "technical": 0.6}'
            )
        )
    ]
    
    categories, scores = plugin._parse_categorization_response(mock_response)
    
    assert categories == ["informational", "technical"]
    assert scores == {"informational": 0.8, "technical": 0.6}

@pytest.mark.asyncio
async def test_run_categorization(plugin, context):
    """Test full categorization run."""
    # Setup mock response
    mock_response = Mock()
    mock_response.choices = [
        Mock(
            message=Mock(
                content='{"informational": 0.8, "technical": 0.6}'
            )
        )
    ]
    context.get_provider().chat.return_value = mock_response
    
    # Setup context
    context["transcript"] = "Sample technical documentation"
    
    # Run categorization
    await plugin.run(context)
    
    # Verify results
    assert "text_categories" in context
    assert "category_confidence_scores" in context
    assert len(context["text_categories"]) == 2
    assert context["text_categories"][0] == "informational"
    assert context["category_confidence_scores"]["technical"] == 0.6

def test_error_handling_invalid_json(plugin):
    """Test handling of invalid JSON response."""
    mock_response = Mock()
    mock_response.choices = [
        Mock(
            message=Mock(
                content='invalid json'
            )
        )
    ]
    
    categories, scores = plugin._parse_categorization_response(mock_response)
    
    assert categories == []
    assert scores == {}

def test_error_handling_invalid_types(plugin):
    """Test handling of responses with invalid value types."""
    # Test with string values instead of numbers
    mock_response = Mock()
    mock_response.choices = [
        Mock(
            message=Mock(
                content='{"category1": "0.8", "category2": "not a number"}'
            )
        )
    ]
    categories, scores = plugin._parse_categorization_response(mock_response)
    assert categories == []
    assert scores == {}
    
    # Test with mixed valid and invalid values
    mock_response.choices[0].message.content = '{"valid": 0.8, "invalid": "0.6"}'
    categories, scores = plugin._parse_categorization_response(mock_response)
    assert categories == ["valid"]
    assert scores == {"valid": 0.8}

def test_error_handling_non_dict_response(plugin):
    """Test handling of non-dictionary responses."""
    # Test with array response
    mock_response = Mock()
    mock_response.choices = [
        Mock(
            message=Mock(
                content='[0.8, 0.6]'
            )
        )
    ]
    categories, scores = plugin._parse_categorization_response(mock_response)
    assert categories == []
    assert scores == {}
    
    # Test with null response
    mock_response.choices[0].message.content = 'null'
    categories, scores = plugin._parse_categorization_response(mock_response)
    assert categories == []
    assert scores == {}
