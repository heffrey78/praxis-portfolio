"""Refactored agent service using dependency injection."""

import logging
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from agents import Agent

from .agent_factory import AgentFactory
from .config.agent_config_loader import AgentConfigLoader
from .conversation_runner import ConversationRunner
from .history.base import ConversationHistoryManager
from .history.file_history import FileHistoryManager
from .history.sqlite_history import SQLiteHistoryManager
from .mcp.mcp_server_manager import MCPServerManager
from .registries.guardrail_registry import GuardrailRegistry
from .registries.tool_registry import ToolRegistry

AgentType = Agent

logger = logging.getLogger(__name__)


class AgentService:
    """
    Orchestrates agent-based conversations using dependency injection.

    This is a much cleaner, testable version of the original monolithic agent service.
    """

    def __init__(
        self,
        agent_name: str,
        agents_base_path: Path = Path("agent_configs"),
        history_storage: str = "file",  # "file" or "sqlite"
        history_path: Optional[Path] = None,
        tool_registry: Optional[ToolRegistry] = None,
        guardrail_registry: Optional[GuardrailRegistry] = None,
        enable_mlflow: bool = True,
    ) -> None:
        """
        Initialize the agent service.

        Args:
            agent_name: Name of the agent configuration to load
            agents_base_path: Base path to agents directory
            history_storage: Type of history storage ("file" or "sqlite") - can be overridden by config
            history_path: Path for history storage (defaults to agent directory)
            tool_registry: Optional pre-configured tool registry
            guardrail_registry: Optional pre-configured guardrail registry
            enable_mlflow: Whether to enable MLflow tracking
        """
        self.agent_name = agent_name
        self.agents_base_path = Path(agents_base_path)

        # Initialize registries
        self.tool_registry = tool_registry or ToolRegistry()
        self.guardrail_registry = guardrail_registry or GuardrailRegistry()

        # Initialize components
        self.config_loader = AgentConfigLoader(self.agents_base_path)
        self.mcp_manager = MCPServerManager()

        # Load configuration
        self.config = self._load_configuration()

        # Get history storage type from config or use parameter default
        config_history_storage = self.config.get("history_storage", history_storage)

        # Initialize history manager
        self.history_manager = self._create_history_manager(
            config_history_storage, history_path
        )

        # Initialize MCP servers from config
        self._register_mcp_servers()

        # Create artifact manager for plugin tools
        from src.core.artifact_manager import ArtifactManager

        artifact_path = self.agents_base_path / self.agent_name / "artifacts"
        artifact_manager = ArtifactManager(base_dir=str(artifact_path))

        # Create agent factory
        self.agent_factory = AgentFactory(
            self.config_loader,
            self.tool_registry,
            self.guardrail_registry,
            self.mcp_manager,
            artifact_manager,
        )

        # Create agents (will be initialized asynchronously)
        self.agent_map: Dict[str, Any] = {}  # Using Any to avoid type issues
        self.default_agent_name: str = self.config.get("default_agent_name", "")

        if not self.default_agent_name:
            raise ValueError("No default agent name specified in config")

        # Type assertion for type checker
        assert self.default_agent_name is not None

        # Create conversation runner
        self.conversation_runner = ConversationRunner(
            self.history_manager, self.mcp_manager, enable_mlflow
        )

        # Flag to track initialization
        self._initialized = False

    def _load_configuration(self) -> Dict[str, Any]:
        """Load agent configuration."""
        try:
            config = self.config_loader.load_agent_config(self.agent_name)
            logger.info(f"Loaded configuration for agent: {self.agent_name}")
            return config
        except Exception as e:
            logger.info(f"Error loading configuration: {e}")
            raise

    def _create_history_manager(
        self, storage_type: str, history_path: Optional[Path]
    ) -> ConversationHistoryManager:
        """Create the appropriate history manager."""
        if storage_type == "file":
            # Default to agent's history directory
            resolved_path: Path
            if history_path is None:
                resolved_path = self.agents_base_path / self.agent_name / "history"
            else:
                resolved_path = history_path
            return FileHistoryManager(resolved_path)
        if storage_type == "sqlite":
            # Default to conversation_history.db in agent's history directory (for consistency)
            db_path: Path
            if history_path is None:
                history_dir: Path = self.agents_base_path / self.agent_name / "history"
                history_dir.mkdir(
                    parents=True, exist_ok=True
                )  # Ensure directory exists
                db_path = history_dir / "conversation_history.db"
            else:
                db_path = history_path / "conversation_history.db"
            return SQLiteHistoryManager(str(db_path))
        raise ValueError(f"Unknown history storage type: {storage_type}")

    def _register_mcp_servers(self) -> None:
        """Register MCP servers from configuration."""
        mcp_servers = self.config.get("mcp_servers", {})

        # Handle both list (empty) and dict formats
        if isinstance(mcp_servers, list):
            # Empty list means no servers to register
            if mcp_servers:
                logger.warning(
                    "MCP servers configured as non-empty list, expected dict or empty list"
                )
            return

        for name, server_config in mcp_servers.items():
            self.mcp_manager.register_server_config(name, server_config)
            logger.info(f"Registered MCP server: {name}")

    async def _ensure_initialized(self) -> None:
        """Ensure agents are initialized."""
        if not self._initialized:
            logger.info("Initializing agents with agent factory")
            logger.info(
                f"Config has _pipeline_tools: {len(self.config.get('_pipeline_tools', {}))}"
            )
            self.agent_map = await self.agent_factory.create_agents(self.config)
            logger.info(f"Created {len(self.agent_map)} agents")
            for name, agent in self.agent_map.items():
                logger.info(
                    f"  Agent '{name}' has {len(getattr(agent, 'tools', []))} tools"
                )
            self._initialized = True
        else:
            # CRITICAL: Check if we already have agents with tools (pipeline context)
            # If so, DO NOT reinitialize!
            has_pipeline_tools = False
            for name, agent in self.agent_map.items():
                tools = getattr(agent, "tools", [])
                if tools and any(
                    hasattr(t, "name") and t.name == "resume_pipeline" for t in tools
                ):
                    has_pipeline_tools = True
                    logger.info(
                        f"Agent '{name}' already has resume_pipeline tool - skipping reinitialization"
                    )
                    break

            if has_pipeline_tools:
                logger.info("Preserving existing agents with pipeline tools")
                return

    async def run_conversation(
        self, session_id: str, user_message: str, stream: bool = False
    ) -> Any:
        """
        Run a conversation turn.

        Args:
            session_id: Unique session identifier
            user_message: User's message
            stream: Whether to stream responses

        Returns:
            Agent response
        """
        await self._ensure_initialized()
        logger.info(
            f"AgentService.run_conversation: Passing {len(self.agent_map)} agents to conversation runner"
        )
        for name, agent in self.agent_map.items():
            logger.info(
                f"  Agent '{name}' has {len(getattr(agent, 'tools', []))} tools"
            )
        return await self.conversation_runner.run_conversation(
            session_id, user_message, self.agent_map, self.default_agent_name, stream
        )

    def register_tool(self, name: str, func: Callable[..., Any]) -> None:
        """Register a tool dynamically."""
        self.tool_registry.register(name, func)

    def register_guardrail(self, name: str, func: Callable[..., Any]) -> None:
        """Register a guardrail dynamically."""
        self.guardrail_registry.register(name, func)

    async def list_agents(self) -> list[str]:
        """List all configured agents."""
        await self._ensure_initialized()
        return list(self.agent_map.keys())

    def get_agent(self, name: str) -> Optional[Any]:  # Using Any to avoid type issues
        """Get a specific agent by name."""
        return self.agent_map.get(name)

    async def cleanup(self) -> None:
        """Cleanup resources including MCP connections."""
        await self.mcp_manager.disconnect_all()
