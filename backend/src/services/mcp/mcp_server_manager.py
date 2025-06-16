"""MCP server connection management."""

import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# Handle MCP imports
try:
    from agents.mcp import MCPServerSse, MCPServerStdio  # type: ignore[import-untyped]

    _mcp_available = True
except ImportError:
    # Create type aliases when agents module is not available
    class _MCPServerSseStub:
        pass

    class _MCPServerStdioStub:
        pass

    MCPServerSse = _MCPServerSseStub  # type: ignore[misc]
    MCPServerStdio = _MCPServerStdioStub  # type: ignore[misc]
    _mcp_available = False

# Use uppercase for module-level constant after initial assignment
MCP_AVAILABLE = _mcp_available


class MCPServerManager:
    """Manages MCP server connections."""

    def __init__(self) -> None:
        """Initialize MCP server manager."""
        self.server_configs: Dict[str, Dict[str, Any]] = {}
        self.server_instances: Dict[str, Any] = {}

    def register_server_config(self, name: str, config: Dict[str, Any]) -> None:
        """
        Register a server configuration.

        Args:
            name: Server name
            config: Server configuration dict
        """
        server_type = config.get("type")
        if not server_type:
            raise ValueError(f"Server config for '{name}' missing 'type'")

        self.server_configs[name] = {
            "type": server_type,
            "name": name,
            "config": config,
            "instance": None,
        }

    async def connect_server(self, name: str) -> Any:
        """
        Connect to a specific server.

        Args:
            name: Server name

        Returns:
            Connected server instance
        """
        if name not in self.server_configs:
            raise ValueError(f"Server '{name}' not registered")

        server_info = self.server_configs[name]

        if server_info["instance"]:
            # Already connected
            return server_info["instance"]

        config = server_info["config"]
        server_type = server_info["type"]

        if server_type == "sse":
            if not MCP_AVAILABLE:
                raise RuntimeError(
                    "MCP functionality not available - agents.mcp import failed"
                )
            if MCPServerSse is None:
                raise RuntimeError("MCPServerSse class not available")

            url = config.get("url")
            if not url:
                raise ValueError(f"SSE server '{name}' missing 'url'")

            cache_tools = config.get("cache_tools_list", False)

            # Create and connect the server
            server = MCPServerSse(
                name=name, params={"url": url}, cache_tools_list=cache_tools
            )
            await server.connect()

            server_info["instance"] = server
            self.server_instances[name] = server

            return server
        if server_type == "filesystem":
            if not MCP_AVAILABLE:
                raise RuntimeError(
                    "MCP functionality not available - agents.mcp import failed"
                )
            if MCPServerStdio is None:
                raise RuntimeError("MCPServerStdio class not available")

            command = config.get("command")
            args = config.get("args", [])

            if not command:
                raise ValueError(f"Filesystem server '{name}' missing 'command'")

            cache_tools = config.get("cache_tools_list", False)

            # Create and connect the server
            server = MCPServerStdio(
                params={"command": command, "args": args}, cache_tools_list=cache_tools
            )
            await server.connect()

            server_info["instance"] = server
            self.server_instances[name] = server

            return server
        raise ValueError(f"Unsupported server type '{server_type}'")

    async def connect_all(self) -> None:
        """Connect to all registered servers."""
        for name in self.server_configs:
            try:
                await self.connect_server(name)
                logger.info(f"Connected to MCP server '{name}'")
            except Exception as e:
                logger.error(f"Failed to connect to server '{name}': {e}")

    async def disconnect_server(self, name: str) -> None:
        """Disconnect a specific server."""
        if name not in self.server_instances:
            return

        server = self.server_instances[name]
        try:
            if hasattr(server, "cleanup"):
                await server.cleanup()
        except Exception as e:
            logger.warning(f"Error cleaning up server '{name}': {e}")

        del self.server_instances[name]
        if name in self.server_configs:
            self.server_configs[name]["instance"] = None

    async def disconnect_all(self) -> None:
        """Disconnect all servers."""
        server_names = list(self.server_instances.keys())
        for name in server_names:
            await self.disconnect_server(name)

    def get_server(self, name: str) -> Optional[Any]:
        """Get a connected server instance by name."""
        return self.server_instances.get(name)

    def get_servers_for_agent(self, server_names: list) -> list:
        """Get connected server instances for an agent."""
        servers = []
        for name in server_names:
            server = self.get_server(name)
            if server:
                servers.append(server)
        return servers
