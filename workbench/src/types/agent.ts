// Agent-specific types will be defined here
export {};

export type HistoryStorageType = 'sqlite' | 'file';

export interface McpServerConfig {
  name: string;
  transport: 'sse' | 'stdio' | 'http';
  url?: string;
  command?: string;
  args?: string[];
  env?: Record<string, string>;
  auth?: {
    type: 'bearer' | 'header';
    token: string;
    headerName?: string;
  };
  tools?: string[];
  cacheToolsList?: boolean;
}

export interface Agent {
  id: string;
  name: string;
  description: string;
  defaultModel: string;
  modelSettings: {
    tool_choice?: 'auto' | 'required' | 'none';
    temperature?: number;
    max_tokens?: number;
    [key: string]: any;
  };
  systemPrompt: string;
  availableTools: string[];
  handoffNames: string[];
  mcpServers: (string | McpServerConfig)[];
  guardrails: string[];
  historyStorage: HistoryStorageType;
}

export interface AgentConfig {
  default_agent_name: string;
  history_storage: HistoryStorageType;
  mcp_servers: Record<
    string,
    {
      type: string;
      url: string;
      cache_tools_list?: boolean;
      [key: string]: any;
    }
  >;
  agents: Agent[];
}

export interface AgentNodeData {
  id: string; // Matches the React Flow node ID
  agent: Agent; // The actual agent configuration object
  badges: {
    tools: boolean;
    mcp: boolean;
    guardrails: boolean;
  };
  state: 'idle' | 'running' | 'error';
}
