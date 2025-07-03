"""Pydantic models for agent plugin interface."""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class AgentInput(BaseModel):
    """Input from previous pipeline steps."""

    topic: Optional[str] = Field(None, description="Topic for agent conversation")
    context: Optional[Dict[str, Any]] = Field(None, description="Additional context")

    model_config = ConfigDict(
        json_schema_extra={
            "input_types": ["*"],
            "input_descriptions": {
                "*": "Agent plugin accepts any inputs as conversation context"
            },
        }
    )


class AgentConfig(BaseModel):
    """Configuration for agent execution."""

    # Agent configuration (inline or file)
    agent_config: Optional[Dict[str, Any]] = Field(
        None, description="Inline agent configuration"
    )

    agent_config_file: Optional[str] = Field(
        None, description="Path to agent config YAML file"
    )

    agent_name: Optional[str] = Field(
        None, description="Name of existing agent (e.g., 'hello-world')"
    )

    # Conversation settings
    mode: Literal["single_turn", "interactive"] = Field(
        default="interactive", description="Execution mode"
    )

    initial_message: Optional[str] = Field(
        None, description="Initial message to send to agent"
    )

    user_message: Optional[str] = Field(
        None, description="User's actual message (for single_turn mode with greeting)"
    )

    system_prompt_postfix: Optional[str] = Field(
        None, description="Additional instructions to append to agent prompt"
    )

    # Session management
    session_id: Optional[str] = Field(
        None, description="Session ID for conversation continuity"
    )

    max_turns: int = Field(
        default=50, description="Maximum conversation turns before timeout"
    )

    # MCP configuration
    mcp_servers: Optional[Dict[str, Any]] = Field(
        None, description="Additional MCP servers for this agent"
    )

    # Plugin tools configuration
    plugin_tools: Optional[Dict[str, Dict[str, Any]]] = Field(
        None,
        description="Plugin-based tools to make available to the agent. "
        "Keys are tool names, values contain 'plugin' name, optional 'config', and 'description'",
    )

    # Completion configuration
    completion: Optional[Dict[str, Any]] = Field(
        None,
        description="Configuration for conversation completion detection. "
        "Includes tool_based and criteria_based settings.",
    )

    # Dialogue automation parameters
    dialogue: Optional[List[str]] = Field(
        None,
        description="Pre-scripted dialogue responses for automated testing. "
        "Can be a list of strings or loaded from file.",
    )
    prompt: Optional[str] = Field(
        None,
        description="System prompt for LLM-based dialogue generation. "
        "Activates LLM mode when provided with dialogue.",
    )
    dialogue_mode: Optional[Literal["direct", "llm"]] = Field(
        None,
        description="Response mode: 'direct' uses dialogue verbatim, "
        "'llm' generates contextual responses. Defaults to 'direct' unless prompt is provided.",
    )

    # Data collection schema
    data_schema: Optional[Dict[str, Any]] = Field(
        None,
        description="JSON schema for structured data collection. "
        "Can be a schema dict or a registered schema name.",
    )
    data_schema_name: Optional[str] = Field(
        None,
        description="Name of a pre-registered data schema to use.",
    )


class AgentOutput(BaseModel):
    """Output from agent execution."""

    conversation_id: str = Field(..., description="Conversation/session ID")

    transcript: str = Field(
        ..., description="Human-readable transcript of the conversation"
    )

    summary: str = Field(..., description="Summary of the conversation")

    artifacts: List[str] = Field(
        default_factory=list, description="List of saved artifact paths"
    )

    metadata: Dict[str, Any] = Field(
        default_factory=dict, description="Additional metadata"
    )

    model_config = ConfigDict(
        json_schema_extra={
            "output_types": ["transcript", "text", "summary", "conversation_id"],
            "output_descriptions": {
                "transcript": "Human-readable transcript of the conversation",
                "text": "Alias for transcript",
                "summary": "Summary of the conversation",
                "conversation_id": "Session ID for resuming",
            },
        }
    )
