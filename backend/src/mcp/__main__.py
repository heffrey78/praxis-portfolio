"""Command-line interface for the Praxis MCP server."""

import argparse
import sys

# Import config to ensure .env file is loaded
import src.config  # noqa: F401

from .server import create_server


def main() -> None:
    """Run the MCP server."""
    parser = argparse.ArgumentParser(description="Run the Praxis MCP server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default="stdio",
        help="Transport protocol to use (default: stdio)",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host to bind to for HTTP transports (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="Port to listen on for HTTP transports (default: 8080)",
    )
    parser.add_argument(
        "--mount-path",
        default="/mcp",
        help="Path to mount the server at for HTTP transports (default: /mcp for StreamableHTTP, /sse for FastMCP's default SSE path)",
    )
    parser.add_argument(
        "--message-path",
        default="/messages/",
        help="Path for SSE messages (default: /messages/)",
    )
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")

    args = parser.parse_args()

    # Prepare settings for FastMCP server
    mcp_settings = {
        "host": args.host,
        "port": args.port,
        "debug": args.debug,
        "log_level": "DEBUG" if args.debug else "INFO",
        # For FastMCP, mount_path from CLI corresponds to sse_path
        "sse_path": args.mount_path,
        "message_path": args.message_path,
    }

    # Create the server
    server = create_server(**mcp_settings)

    # Run the server with the specified transport
    try:
        # FastMCP.run() only takes 'transport'
        server.run(transport=args.transport)
    except KeyboardInterrupt:
        print("Server stopped by user")
        return 0
    except Exception as e:
        import traceback

        print(f"Error running server: {repr(e)}", file=sys.stderr)
        print("\n--- Full Traceback ---", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        print("--- End Traceback ---\n", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
