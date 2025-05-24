"""Agent configuration loader."""
import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional, List


class AgentConfigLoader:
    """Loads agent configurations from YAML files."""
    
    def __init__(self, agents_base_path: Path):
        """
        Initialize config loader.
        
        Args:
            agents_base_path: Base path to agents directory
        """
        self.agents_base_path = Path(agents_base_path)
    
    def load_agent_config(self, agent_name: str) -> Dict[str, Any]:
        """
        Load configuration for a specific agent.
        
        Args:
            agent_name: Name/identifier of the agent (directory name)
            
        Returns:
            Loaded configuration dictionary
            
        Raises:
            FileNotFoundError: If config file not found
            yaml.YAMLError: If config is invalid
        """
        agent_dir = self.agents_base_path / agent_name
        config_file = agent_dir / "agent_config.yaml"
        
        if not config_file.exists():
            raise FileNotFoundError(f"Agent config not found: {config_file}")
        
        with open(config_file, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        if not isinstance(config, dict):
            raise ValueError(f"Invalid config structure in {config_file}")
        
        # Store the agent directory for prompt loading
        config['_agent_dir'] = agent_dir
        
        return config
    
    def load_prompt(self, agent_dir: Path, prompt_filename: str) -> str:
        """
        Load a prompt file from an agent's prompts directory.
        
        Args:
            agent_dir: Agent directory path
            prompt_filename: Name of the prompt file
            
        Returns:
            Loaded prompt text
        """
        prompts_dir = agent_dir / "prompts"
        prompt_path = prompts_dir / prompt_filename
        
        if not prompt_path.exists():
            raise FileNotFoundError(f"Prompt not found: {prompt_path}")
        
        with open(prompt_path, 'r', encoding='utf-8') as f:
            prompt_data = yaml.safe_load(f)
        
        if isinstance(prompt_data, dict) and 'prompt' in prompt_data:
            return prompt_data['prompt']
        else:
            # If it's just plain text or doesn't have 'prompt' key
            return str(prompt_data)
    
    def list_available_agents(self) -> List[str]:
        """List all available agent configurations."""
        agents = []
        
        if not self.agents_base_path.exists():
            return agents
        
        for item in self.agents_base_path.iterdir():
            if item.is_dir():
                config_file = item / "agent_config.yaml"
                if config_file.exists():
                    agents.append(item.name)
        
        return sorted(agents) 