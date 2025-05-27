import { McpServerConfig } from '../types/agent';

export interface McpConnectionResult {
  success: boolean;
  error?: string;
  tools?: string[];
  serverInfo?: {
    name: string;
    version: string;
  };
}

/**
 * Test connection to an MCP server
 */
export async function testMcpConnection(config: McpServerConfig): Promise<McpConnectionResult> {
  try {
    // For SSE/HTTP connections
    if (config.transport === 'sse' || config.transport === 'http') {
      if (!config.url) {
        return { success: false, error: 'URL is required for SSE/HTTP transport' };
      }

      const headers: Record<string, string> = {
        'Content-Type': 'application/json',
      };

      // Add authentication headers if configured
      if (config.auth) {
        if (config.auth.type === 'bearer') {
          headers['Authorization'] = `Bearer ${config.auth.token}`;
        } else if (config.auth.type === 'header' && config.auth.headerName) {
          headers[config.auth.headerName] = config.auth.token;
        }
      }

      // Test basic connectivity
      const response = await fetch(config.url, {
        method: 'GET',
        headers,
        signal: AbortSignal.timeout(5000), // 5 second timeout
      });

      if (!response.ok) {
        return {
          success: false,
          error: `HTTP ${response.status}: ${response.statusText}`,
        };
      }

      // Try to get server info if available
      try {
        const data = await response.json();
        return {
          success: true,
          serverInfo: data.serverInfo || { name: config.name, version: 'unknown' },
          tools: data.tools || [],
        };
      } catch {
        // If JSON parsing fails, still consider it a successful connection
        return {
          success: true,
          serverInfo: { name: config.name, version: 'unknown' },
        };
      }
    }

    // For STDIO connections, we can't really test them in the browser
    // but we can validate the configuration
    if (config.transport === 'stdio') {
      if (!config.command) {
        return { success: false, error: 'Command is required for STDIO transport' };
      }

      return {
        success: true,
        serverInfo: { name: config.name, version: 'unknown' },
        tools: config.tools || [],
      };
    }

    return { success: false, error: 'Unsupported transport type' };
  } catch (error) {
    return {
      success: false,
      error: error instanceof Error ? error.message : 'Unknown error occurred',
    };
  }
}

/**
 * Validate MCP server configuration
 */
export function validateMcpConfig(config: Partial<McpServerConfig>): string[] {
  const errors: string[] = [];

  if (!config.name?.trim()) {
    errors.push('Server name is required');
  }

  if (!config.transport) {
    errors.push('Transport type is required');
  }

  if (config.transport === 'sse' || config.transport === 'http') {
    if (!config.url?.trim()) {
      errors.push('URL is required for SSE/HTTP transport');
    } else {
      try {
        new URL(config.url);
      } catch {
        errors.push('Invalid URL format');
      }
    }
  }

  if (config.transport === 'stdio') {
    if (!config.command?.trim()) {
      errors.push('Command is required for STDIO transport');
    }
  }

  return errors;
}

/**
 * Generate example configurations for common MCP servers
 */
export function getExampleMcpConfigs(): McpServerConfig[] {
  return [
    {
      name: 'filesystem',
      transport: 'stdio',
      command: 'npx',
      args: ['-y', '@modelcontextprotocol/server-filesystem', '/path/to/allowed/files'],
      cacheToolsList: true,
    },
    {
      name: 'playwright',
      transport: 'stdio',
      command: 'npx',
      args: ['-y', '@modelcontextprotocol/server-playwright'],
      cacheToolsList: true,
    },
    {
      name: 'github',
      transport: 'stdio',
      command: 'npx',
      args: ['-y', '@modelcontextprotocol/server-github'],
      env: {
        GITHUB_PERSONAL_ACCESS_TOKEN: 'your-token-here',
      },
      cacheToolsList: true,
    },
    {
      name: 'custom-sse-server',
      transport: 'sse',
      url: 'http://127.0.0.1:8081/mcp',
      auth: {
        type: 'bearer',
        token: 'your-token-here',
      },
      cacheToolsList: true,
    },
  ];
}
