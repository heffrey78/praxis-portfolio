"""Tests for the AgentInfoService."""
import pytest
from pathlib import Path
from unittest.mock import patch, mock_open
import yaml

from src.services.agent_info_service import AgentInfoService, AgentInfo, MCPServerConfig


@pytest.fixture
def mock_agent_config():
    """Mock agent configuration data."""
    return {
        "default_agent_name": "Hello World Agent",
        "history_storage": "sqlite",
        "mcp_servers": {
            "test_server": {
                "type": "sse",
                "url": "http://localhost:8000/sse",
                "cache_tools_list": True
            }
        },
        "agents": [
            {
                "name": "Hello World Agent",
                "prompt": "hello_world_agent.yaml",
                "handoff_description": "A simple hello world agent",
                "model": "gpt-4.1-nano",
                "model_settings": {"tool_choice": "auto"},
                "tools": [],
                "mcp_server_names": [],
                "handoff_names": ["Inline Prompt Agent"],
                "output_guardrails": []
            },
            {
                "name": "Inline Prompt Agent",
                "prompt": "You are an inline prompt agent for testing.",
                "handoff_description": "A test agent using inline prompt",
                "model": "gpt-4.1-nano",
                "model_settings": {"tool_choice": "auto"},
                "tools": [],
                "mcp_server_names": [],
                "handoff_names": ["Hello World Agent"],
                "output_guardrails": []
            }
        ]
    }


@pytest.fixture
def mock_prompt_file():
    """Mock prompt file content."""
    return {
        "prompt": "You are a friendly Hello World Agent, a simple demonstration of the Praxis agent system."
    }


class TestAgentInfoService:
    """Test cases for AgentInfoService."""
    
    def test_parse_agent_info_with_entry_point(self, mock_agent_config, mock_prompt_file):
        """Test that entry point is correctly identified."""
        service = AgentInfoService()
        
        # Mock file operations
        with patch('pathlib.Path.exists', return_value=True), \
             patch('builtins.open', mock_open(read_data=yaml.dump(mock_prompt_file))), \
             patch('yaml.safe_load', return_value=mock_prompt_file):
            
            agent_infos = service._parse_agent_info("hello-world", mock_agent_config)
        
        # Should have 2 agents
        assert len(agent_infos) == 2
        
        # Find the entry point agent
        entry_point_agent = next((agent for agent in agent_infos if agent.is_entry_point), None)
        assert entry_point_agent is not None
        assert entry_point_agent.name == "Hello World Agent"
        assert entry_point_agent.is_entry_point is True
        
        # Find the non-entry point agent
        non_entry_point_agent = next((agent for agent in agent_infos if not agent.is_entry_point), None)
        assert non_entry_point_agent is not None
        assert non_entry_point_agent.name == "Inline Prompt Agent"
        assert non_entry_point_agent.is_entry_point is False
    
    def test_parent_configuration_is_set(self, mock_agent_config, mock_prompt_file):
        """Test that parent configuration is correctly set."""
        service = AgentInfoService()
        
        with patch('pathlib.Path.exists', return_value=True), \
             patch('builtins.open', mock_open(read_data=yaml.dump(mock_prompt_file))), \
             patch('yaml.safe_load', return_value=mock_prompt_file):
            
            agent_infos = service._parse_agent_info("hello-world", mock_agent_config)
        
        for agent in agent_infos:
            assert agent.parent_configuration == "hello-world"
    
    def test_handoff_targets_resolution(self, mock_agent_config, mock_prompt_file):
        """Test that handoff targets are correctly resolved."""
        service = AgentInfoService()
        
        with patch('pathlib.Path.exists', return_value=True), \
             patch('builtins.open', mock_open(read_data=yaml.dump(mock_prompt_file))), \
             patch('yaml.safe_load', return_value=mock_prompt_file):
            
            agent_infos = service._parse_agent_info("hello-world", mock_agent_config)
            
            # Create a mock agents dict
            agents_dict = {agent.id: agent for agent in agent_infos}
            
            # Resolve handoff targets
            service._resolve_handoff_targets(agents_dict)
        
        # Check that handoff targets are resolved
        hello_world_agent = next((agent for agent in agent_infos if agent.name == "Hello World Agent"), None)
        assert hello_world_agent is not None
        assert len(hello_world_agent.handoff_targets) == 1
        assert hello_world_agent.handoff_targets[0].name == "Inline Prompt Agent"
        
        inline_prompt_agent = next((agent for agent in agent_infos if agent.name == "Inline Prompt Agent"), None)
        assert inline_prompt_agent is not None
        assert len(inline_prompt_agent.handoff_targets) == 1
        assert inline_prompt_agent.handoff_targets[0].name == "Hello World Agent"
    
    def test_get_entry_point_agents(self, mock_agent_config, mock_prompt_file):
        """Test getting entry point agents."""
        service = AgentInfoService()
        
        with patch('pathlib.Path.exists', return_value=True), \
             patch('builtins.open', mock_open(read_data=yaml.dump(mock_prompt_file))), \
             patch('yaml.safe_load', return_value=mock_prompt_file), \
             patch.object(service, '_discover_agents') as mock_discover:
            
            # Mock the discovered agents
            agent_infos = service._parse_agent_info("hello-world", mock_agent_config)
            agents_dict = {agent.id: agent for agent in agent_infos}
            service._resolve_handoff_targets(agents_dict)
            mock_discover.return_value = agents_dict
            
            entry_points = service.get_entry_point_agents()
        
        assert len(entry_points) == 1
        assert entry_points[0].name == "Hello World Agent"
        assert entry_points[0].is_entry_point is True
    
    def test_get_agents_by_configuration(self, mock_agent_config, mock_prompt_file):
        """Test getting agents by configuration."""
        service = AgentInfoService()
        
        with patch('pathlib.Path.exists', return_value=True), \
             patch('builtins.open', mock_open(read_data=yaml.dump(mock_prompt_file))), \
             patch('yaml.safe_load', return_value=mock_prompt_file), \
             patch.object(service, '_discover_agents') as mock_discover:
            
            # Mock the discovered agents
            agent_infos = service._parse_agent_info("hello-world", mock_agent_config)
            agents_dict = {agent.id: agent for agent in agent_infos}
            service._resolve_handoff_targets(agents_dict)
            mock_discover.return_value = agents_dict
            
            config_agents = service.get_agents_by_configuration("hello-world")
        
        assert len(config_agents) == 2
        assert all(agent.parent_configuration == "hello-world" for agent in config_agents)
    
    def test_get_configuration_names(self, mock_agent_config, mock_prompt_file):
        """Test getting configuration names."""
        service = AgentInfoService()
        
        with patch('pathlib.Path.exists', return_value=True), \
             patch('builtins.open', mock_open(read_data=yaml.dump(mock_prompt_file))), \
             patch('yaml.safe_load', return_value=mock_prompt_file), \
             patch.object(service, '_discover_agents') as mock_discover:
            
            # Mock the discovered agents
            agent_infos = service._parse_agent_info("hello-world", mock_agent_config)
            agents_dict = {agent.id: agent for agent in agent_infos}
            service._resolve_handoff_targets(agents_dict)
            mock_discover.return_value = agents_dict
            
            config_names = service.get_configuration_names()
        
        assert "hello-world" in config_names 