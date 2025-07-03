"""Canonical agent specification model.

This module provides a unified representation of agent configuration,
eliminating the fragmentation between YAML files, Pydantic models,
and ad-hoc dictionaries.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import yaml
from pydantic import BaseModel, Field


class ToolRef(BaseModel):
    """Reference to a tool in the tool registry."""

    id: str = Field(description="Unique tool identifier")
    config: Dict[str, Any] = Field(
        default_factory=dict, description="Tool-specific configuration"
    )

    class Config:
        frozen = True


class LLMConfig(BaseModel):
    """LLM configuration for the agent."""

    model: str = Field(default="gpt-4.1-nano", description="Model identifier")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: Optional[int] = Field(default=None, ge=1)
    tool_choice: str = Field(default="auto", description="Tool choice strategy")

    class Config:
        extra = "allow"  # Allow additional model-specific settings


class MemoryConfig(BaseModel):
    """Memory configuration for the agent."""

    type: str = Field(default="ephemeral", description="Memory storage type")
    max_messages: int = Field(default=100, ge=1)
    summarization_threshold: int = Field(default=50, ge=1)

    class Config:
        extra = "allow"


@dataclass
class ConversationState:
    """Runtime conversation state."""

    messages: List[Dict[str, Any]] = field(default_factory=list)
    turn_count: int = 0
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    collected_data: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "messages": self.messages,
            "turn_count": self.turn_count,
            "tool_calls": self.tool_calls,
            "collected_data": self.collected_data,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConversationState":
        """Create from dictionary."""
        return cls(
            messages=data.get("messages", []),
            turn_count=data.get("turn_count", 0),
            tool_calls=data.get("tool_calls", []),
            collected_data=data.get("collected_data", {}),
        )


class AgentSpec(BaseModel):
    """Canonical agent specification.

    This model contains everything required to run or resume an agent session,
    providing a single source of truth for agent configuration.
    """

    # Identity
    id: str = Field(description="Unique agent identifier")
    name: str = Field(description="Display name")
    version: str = Field(default="1.0.0", description="Specification version")

    # Configuration
    prompt: str = Field(description="System prompt / persona")
    llm_config: LLMConfig = Field(default_factory=LLMConfig)
    memory_config: MemoryConfig = Field(default_factory=MemoryConfig)

    # Tools
    tool_refs: List[ToolRef] = Field(
        default_factory=list, description="References to tools in the registry"
    )

    # Runtime state (not persisted to YAML)
    conversation_state: Optional[ConversationState] = Field(
        default=None,
        exclude=True,  # Don't include in YAML serialization
        description="Current conversation state",
    )

    class Config:
        extra = "forbid"  # Strict validation
        use_enum_values = True

    @classmethod
    def from_yaml(cls, path: Union[str, Path]) -> "AgentSpec":
        """Load agent specification from YAML file.

        Args:
            path: Path to YAML file

        Returns:
            AgentSpec instance
        """
        path = Path(path)
        with Path(path).open() as f:
            data = yaml.safe_load(f)

        # Handle legacy format conversions
        if "agents" in data and isinstance(data["agents"], list):
            # Old format with list of agents
            agent_data = data["agents"][0] if data["agents"] else {}
            spec_data = {
                "id": data.get("default_agent_name", agent_data.get("name", "agent")),
                "name": agent_data.get("name", "Agent"),
                "prompt": agent_data.get("prompt", "You are a helpful assistant"),
                "llm_config": {
                    "model": agent_data.get("model", "gpt-4.1-nano"),
                    **agent_data.get("model_settings", {}),
                },
                "tool_refs": [
                    {"id": tool} if isinstance(tool, str) else tool
                    for tool in agent_data.get("tools", [])
                ],
            }
        else:
            # New canonical format
            spec_data = data

        return cls(**spec_data)

    def to_yaml(self) -> str:
        """Convert to YAML string.

        Returns:
            YAML representation
        """
        # Convert to dict, excluding runtime state
        data = self.dict(exclude={"conversation_state"}, exclude_none=True)

        # Clean up for better YAML formatting
        if not data["tool_refs"]:
            del data["tool_refs"]

        return yaml.dump(data, default_flow_style=False, sort_keys=False)

    def persist(self, artifacts_dir: Union[str, Path]) -> Path:
        """Persist agent spec and state to artifacts directory.

        Args:
            artifacts_dir: Directory to save files

        Returns:
            Path to saved specification file
        """
        artifacts_dir = Path(artifacts_dir)
        artifacts_dir.mkdir(parents=True, exist_ok=True)

        # Save specification
        spec_path = artifacts_dir / f"agent_spec_{self.id}.yaml"
        with Path(spec_path).open("w") as f:
            f.write(self.to_yaml())

        # Save conversation state if present
        if self.conversation_state:
            state_path = artifacts_dir / f"agent_state_{self.id}.json"
            with Path(state_path).open("w") as f:
                json.dump(self.conversation_state.to_dict(), f, indent=2)

        return spec_path

    @classmethod
    def load(cls, artifacts_dir: Union[str, Path], agent_id: str) -> "AgentSpec":
        """Load agent spec and state from artifacts directory.

        Args:
            artifacts_dir: Directory containing saved files
            agent_id: Agent identifier

        Returns:
            AgentSpec with restored state
        """
        artifacts_dir = Path(artifacts_dir)

        # Load specification
        spec_path = artifacts_dir / f"agent_spec_{agent_id}.yaml"
        if not spec_path.exists():
            raise FileNotFoundError(f"Agent spec not found: {spec_path}")

        spec = cls.from_yaml(spec_path)

        # Load conversation state if present
        state_path = artifacts_dir / f"agent_state_{agent_id}.json"
        if state_path.exists():
            with Path(state_path).open() as f:
                state_data = json.load(f)
                spec.conversation_state = ConversationState.from_dict(state_data)

        return spec

    def get_tool_ids(self) -> List[str]:
        """Get list of tool IDs for registry lookup.

        Returns:
            List of tool identifiers
        """
        return [ref.id for ref in self.tool_refs]

    def update_state(self, **kwargs: Any) -> None:
        """Update conversation state.

        Args:
            **kwargs: State fields to update
        """
        if not self.conversation_state:
            self.conversation_state = ConversationState()

        for key, value in kwargs.items():
            if hasattr(self.conversation_state, key):
                setattr(self.conversation_state, key, value)
