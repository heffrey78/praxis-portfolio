# Praxis MCP Server

This document provides instructions on how to run the Praxis MCP (Model Context Protocol) server and connect to it using various clients, including the MCP Inspector and AI assistants.

## Running the Praxis MCP Server

```bash
pdm run mcp-dev
```
this is the same as running:

```bash
pdm run mcp -- --transport sse --host 127.0.0.1 --port 8081 --mount-path /mcp 2>&1 | tee logs/mcp.log
```

The Praxis MCP server can be run with different transport protocols. The primary way to run the server is using the `pdm run mcp` command from the root of the `backend` project. Additional arguments can be passed to the server script after a `--` separator.

### 1. STDIO (Standard Input/Output)

This is the default mode if no transport-specific arguments (like `--port`) are provided. It's suitable for direct CLI interactions or when an MCP client (like the Inspector in CLI mode, or another program) will manage the server process.

```bash
# From the backend project root
pdm run mcp
```
Or explicitly:
```bash
pdm run mcp -- --transport stdio
```

**Use Cases:**
*   Local development and testing.
*   Integration with CLI-based MCP clients.
*   When another tool (like the MCP Inspector CLI or a programmatic client) launches and manages the server process.

### 2. SSE (Server-Sent Events)

This mode runs an HTTP server that uses Server-Sent Events for communication. It's a common way for web-based clients like the MCP Inspector UI to connect.

```bash
# From the backend project root
pdm run mcp -- --transport sse --host 127.0.0.1 --port 8081 --mount-path /mcp
```
*   `--transport sse`: Specifies SSE mode.
*   `--host <address>`: Host to bind to (e.g., `127.0.0.1` for localhost).
*   `--port <number>`: Port to listen on (e.g., `8081`).
*   `--mount-path <path>`: The base HTTP path for the SSE endpoint (e.g., `/mcp`). The server will output the full connection URL on startup.

**Use Cases:**
*   Connecting with the MCP Inspector UI.
*   Interfacing with web-based MCP clients that support SSE.
*   **Note:** The MCP Inspector logs indicate SSE is deprecated in favor of Streamable HTTP, but it is still functional.

### 3. Streamable HTTP - this is what you want for cursor

This mode runs an HTTP server where MCP messages are streamed over standard HTTP POST requests and responses. This is often the preferred HTTP-based transport.

```bash
# From the backend project root
pdm run mcp -- --transport streamable-http --host 127.0.0.1 --port 8081 --mount-path /mcp
```
*   `--transport streamable-http`: Specifies Streamable HTTP mode.
*   `--host <address>`: Host to bind to.
*   `--port <number>`: Port to listen on.
*   `--mount-path <path>`: While the server starts on the base URL (`http://host:port`), this argument in `__main__.py` historically influences the `sse_path`. For Streamable HTTP, the server's core endpoints (e.g., `/tools/list`) are typically directly off the base URL.

**Use Cases:**
*   Modern web-based MCP clients, including the MCP Inspector UI.
*   Programmatic clients that prefer standard HTTP streaming.

## Connecting with the MCP Inspector

The MCP Inspector (`@modelcontextprotocol/inspector`) is a visual tool for testing and debugging MCP servers.

### 1. Connecting to an STDIO Server

When your Praxis MCP server is started in STDIO mode (or if the Inspector starts it), you use the Inspector's CLI mode:

```bash
npx @modelcontextprotocol/inspector --cli pdm run mcp -- --transport stdio
```
*   The command `pdm run mcp -- --transport stdio` is what the Inspector will execute.
*   The Inspector UI will then connect to this process via STDIO.

Alternatively, if you start the Praxis server in STDIO mode yourself in one terminal, you can tell the Inspector to launch it:
1.  Open MCP Inspector UI (usually `http://localhost:6274`).
2.  Transport Type: `stdio`.
3.  Server Command: `pdm`
4.  Server Arguments: `run mcp -- --transport stdio` (ensure paths are correct if pdm is not in PATH or your CWD for the inspector process is different).

### 2. Connecting to an SSE Server

1.  Start the Praxis MCP server in SSE mode as described above (e.g., `pdm run mcp -- --transport sse --port 8081 --mount-path /mcp`).
2.  Open the MCP Inspector UI.
3.  Set "Transport Type" to **SSE**.
4.  Set "URL" to the address printed by the server, typically `http://127.0.0.1:8081/mcp`.
5.  Click "Connect".

### 3. Connecting to a Streamable HTTP Server

1.  Start the Praxis MCP server in Streamable HTTP mode (e.g., `pdm run mcp -- --transport streamable-http --port 8081`).
2.  Open the MCP Inspector UI.
3.  Set "Transport Type" to **streamable-http**.
4.  Set "URL" to the base address, typically `http://127.0.0.1:8081`.
5.  Click "Connect".

## Connecting with Other Clients (AI Assistants, Custom Scripts)

The Praxis MCP server is designed to be used by various MCP-compliant clients.

### AI Assistants (Claude, Cursor, etc.)

Many AI assistants that support tool use or function calling can interact with MCP servers. The general steps involve:

1.  **Server Discovery/Configuration:**
    *   The AI assistant needs to know how to start or connect to your Praxis MCP server. This might involve:
        *   Configuring the assistant with a command to launch your server in STDIO mode (similar to the Inspector's CLI mode).
        *   Providing the assistant with the URL if your server is running in SSE or Streamable HTTP mode.
    *   Refer to the specific AI assistant's documentation for how it discovers/manages MCP servers (e.g., `claude_desktop_config.json` for Claude for Desktop, or environment variables/settings for others). An example for Claude Desktop involves defining the server command in its JSON configuration, often pointing to a script that runs your MCP server in STDIO mode.

2.  **Capability Exchange:**
    *   Once connected, the AI assistant will typically query the server for its capabilities, including available tools, resources, and prompts.

3.  **Interaction:**
    *   The AI will then use these capabilities. For example, if it needs to perform an action, it might call one of the tools exposed by the Praxis MCP server. If it needs contextual information, it might read a resource.

**Example Configuration Mindset (Conceptual for an AI Assistant):**
If an AI assistant uses a configuration file to define how to launch MCP servers (often in STDIO mode), you might configure it like this (example syntax):

```json
// Conceptual AI Assistant MCP Server Configuration
{
  "mcpServers": {
    "praxis_server": {
      "type": "sse",
      "url": "http://127.0.0.1:8081/mcp"
    }
  }
}
```

### Custom Python Clients (using MCP Python SDK)

You can build your own Python clients to interact with the Praxis MCP server using the `mcp` Python SDK.

1.  **Installation:**
    ```bash
    pip install mcp
    # or
    pdm add mcp
    ```

2.  **Connecting to an STDIO Server:**

    ```python
    import asyncio
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def main():
        server_params = StdioServerParameters(
            command="pdm",
            args=["run", "mcp", "--", "--transport", "stdio"],
            # Ensure the CWD for the command is your project's backend root
            # This might require launching this client script from the backend root
            # or specifying a 'cwd' if StdioServerParameters supports it directly
            # or using absolute paths for 'pdm' if necessary.
        )
        async with stdio_client(server_params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                print("Initialized with STDIO server.")
                
                tools = await session.list_tools()
                print(f"Available tools: {[tool.name for tool in tools.tools]}")
                
                # Example: Call a tool (replace with actual tool and args)
                # try:
                #     result = await session.call_tool("your_tool_name", {"arg_name": "value"})
                #     print(f"Tool call result: {result.content}")
                # except Exception as e:
                #     print(f"Error calling tool: {e}")

    if __name__ == "__main__":
        asyncio.run(main())
    ```

3.  **Connecting to an HTTP Server (SSE or Streamable HTTP):**
    The `mcp` Python SDK provides client capabilities for HTTP-based transports as well.

    **For Streamable HTTP:**
    ```python
    import asyncio
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    async def main():
        server_url = "http://127.0.0.1:8081" # Base URL of your Streamable HTTP server
        async with streamablehttp_client(server_url) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                print(f"Initialized with Streamable HTTP server at {server_url}")
                
                tools = await session.list_tools()
                print(f"Available tools: {[tool.name for tool in tools.tools]}")

    if __name__ == "__main__":
        asyncio.run(main())
    ```

    **For SSE:**
    The SDK has SSE client capabilities (`mcp.client.sse.sse_client`). You would use it similarly, providing the full SSE endpoint URL.

    ```python
    import asyncio
    from mcp import ClientSession
    from mcp.client.sse import sse_client

    async def main():
        sse_url = "http://127.0.0.1:8081/mcp" # Full URL to your SSE endpoint
        async with sse_client(http_url=sse_url) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                print(f"Initialized with SSE server at {sse_url}")

                tools = await session.list_tools()
                print(f"Available tools: {[tool.name for tool in tools.tools]}")

    if __name__ == "__main__":
        asyncio.run(main())
    ```

Refer to the [MCP Python SDK documentation](https://github.com/modelcontextprotocol/python-sdk) for more detailed examples and advanced client usage. 