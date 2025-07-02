"""Agent configuration loader."""

import os
import re
from pathlib import Path
from typing import Any, Dict, List

import yaml


class AgentConfigLoader:
    """Loads agent configurations from YAML files."""

    def __init__(self, agents_base_path: Path) -> None:
        """
        Initialize config loader.

        Args:
            agents_base_path: Base path to agents directory
        """
        self.agents_base_path = Path(agents_base_path)

    def _expand_env_vars(self, value: Any) -> Any:
        """
        Recursively expand environment variables in configuration values.

        Supports ${VAR_NAME:-default_value} syntax.

        Args:
            value: Configuration value (can be str, dict, list, etc.)

        Returns:
            Value with environment variables expanded
        """
        if isinstance(value, str):
            # Pattern to match ${VAR:-default} or ${VAR}
            pattern = r"\$\{([^}]+)\}"

            def replacer(match: re.Match[str]) -> str:
                var_expr = match.group(1)
                if ":-" in var_expr:
                    var_name, default_value = var_expr.split(":-", 1)
                    return os.environ.get(var_name, default_value)
                return os.environ.get(var_expr, match.group(0))

            return re.sub(pattern, replacer, value)
        if isinstance(value, dict):
            return {k: self._expand_env_vars(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self._expand_env_vars(item) for item in value]
        return value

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

        with config_file.open("r", encoding="utf-8") as f:
            config = yaml.safe_load(f)

        if not isinstance(config, dict):
            raise ValueError(f"Invalid config structure in {config_file}")

        # Expand environment variables in the configuration
        config = self._expand_env_vars(config)

        # Store the agent directory for prompt loading
        config["_agent_dir"] = agent_dir

        return config

    def load_prompt(self, agent_dir: Path, prompt_value: str) -> str:
        """
        Load a prompt either from inline text or from an external file.

        Args:
            agent_dir: Agent directory path
            prompt_value: Either inline prompt text or filename of external prompt file

        Returns:
            Loaded prompt text

        Raises:
            FileNotFoundError: If external prompt file not found
            ValueError: If prompt is empty or invalid
        """
        # Check if this looks like a filename (ends with .yaml or .yml)
        if prompt_value.endswith((".yaml", ".yml")):
            # External file mode
            return self._load_external_prompt(agent_dir, prompt_value)
        # Inline prompt mode
        return self._validate_inline_prompt(prompt_value)

    def _load_external_prompt(self, agent_dir: Path, prompt_filename: str) -> str:
        """Load prompt from external YAML file."""
        prompts_dir = agent_dir / "prompts"
        prompt_path = prompts_dir / prompt_filename

        if not prompt_path.exists():
            raise FileNotFoundError(f"Prompt file not found: {prompt_path}")

        try:
            with prompt_path.open("r", encoding="utf-8") as f:
                prompt_data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML in prompt file {prompt_path}: {e}") from e

        if isinstance(prompt_data, dict) and "prompt" in prompt_data:
            prompt_text = prompt_data["prompt"]
        else:
            # If it's just plain text or doesn't have 'prompt' key
            prompt_text = str(prompt_data)

        if not prompt_text or not prompt_text.strip():
            raise ValueError(f"Empty prompt in file: {prompt_path}")

        return prompt_text.strip()

    def _validate_inline_prompt(self, prompt_text: str) -> str:
        """Validate and return inline prompt text."""
        if not prompt_text or not prompt_text.strip():
            raise ValueError("Inline prompt cannot be empty")

        return prompt_text.strip()

    def list_available_agents(self) -> List[str]:
        """List all available agent configurations."""
        agents: List[str] = []

        if not self.agents_base_path.exists():
            return agents

        for item in self.agents_base_path.iterdir():
            if item.is_dir():
                config_file = item / "agent_config.yaml"
                if config_file.exists():
                    agents.append(item.name)

        return sorted(agents)
