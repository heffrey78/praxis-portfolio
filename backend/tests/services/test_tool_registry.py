"""Tests for the ToolRegistry."""
import pytest
from src.services.registries.tool_registry import ToolRegistry


def sample_tool(data):
    """Sample tool function for testing."""
    return f"processed: {data}"


def another_tool(x, y):
    """Another sample tool function."""
    return x + y


class TestToolRegistry:
    """Test cases for ToolRegistry."""
    
    def test_register_tool(self):
        """Test registering a tool."""
        # Arrange
        registry = ToolRegistry()
        
        # Act
        registry.register("sample_tool", sample_tool)
        
        # Assert
        assert "sample_tool" in registry.list_names()
        assert registry.get("sample_tool") == sample_tool
    
    def test_register_invalid_tool(self):
        """Test registering non-callable raises error."""
        # Arrange
        registry = ToolRegistry()
        
        # Act & Assert
        with pytest.raises(ValueError, match="Tool 'invalid' must be callable"):
            registry.register("invalid", "not_callable")
    
    def test_get_nonexistent_tool(self):
        """Test getting a tool that doesn't exist."""
        # Arrange
        registry = ToolRegistry()
        
        # Act
        result = registry.get("nonexistent")
        
        # Assert
        assert result is None
    
    def test_multiple_tools(self):
        """Test registering multiple tools."""
        # Arrange
        registry = ToolRegistry()
        
        # Act
        registry.register("tool1", sample_tool)
        registry.register("tool2", another_tool)
        
        # Assert
        assert len(registry.list_names()) == 2
        assert "tool1" in registry.list_names()
        assert "tool2" in registry.list_names()
        
        # Test functionality
        tool1 = registry.get("tool1")
        tool2 = registry.get("tool2")
        
        assert tool1 is not None
        assert tool2 is not None
        
        assert tool1("test") == "processed: test"
        assert tool2(5, 3) == 8
    
    def test_clear_registry(self):
        """Test clearing the registry."""
        # Arrange
        registry = ToolRegistry()
        registry.register("tool1", sample_tool)
        registry.register("tool2", another_tool)
        
        # Act
        registry.clear()
        
        # Assert
        assert len(registry.list_names()) == 0
        assert registry.get("tool1") is None
    
    def test_overwrite_tool(self):
        """Test overwriting an existing tool."""
        # Arrange
        registry = ToolRegistry()
        registry.register("tool", sample_tool)
        
        # Act
        registry.register("tool", another_tool)
        
        # Assert
        assert registry.get("tool") == another_tool
        assert len(registry.list_names()) == 1 