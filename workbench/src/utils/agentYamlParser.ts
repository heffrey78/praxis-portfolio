// YAML import/export functionality for agents will be defined here

import * as yaml from 'js-yaml';
import { Agent, AgentConfig, HistoryStorageType } from '../types/agent';

/**
 * Parses a YAML string into an AgentConfig object
 * @param yamlString The YAML string to parse
 * @returns The parsed AgentConfig object
 * @throws Error if the YAML is invalid or doesn't match the expected structure
 */
export function parseAgentYaml(yamlString: string): AgentConfig {
  try {
    const parsed = yaml.load(yamlString) as any;

    // Validate required fields
    if (!parsed.default_agent_name || typeof parsed.default_agent_name !== 'string') {
      throw new Error('Missing or invalid "default_agent_name" field');
    }

    if (!parsed.agents || !Array.isArray(parsed.agents)) {
      throw new Error('Missing or invalid "agents" field - must be an array');
    }

    // Parse and validate agents
    const agents: Agent[] = parsed.agents.map((agentData: any, index: number) => {
      if (!agentData.name || typeof agentData.name !== 'string') {
        throw new Error(`Agent at index ${index} missing required "name" field`);
      }

      if (!agentData.prompt || typeof agentData.prompt !== 'string') {
        throw new Error(`Agent "${agentData.name}" missing required "prompt" field`);
      }

      // Generate ID if not present
      const agentId =
        agentData.id || `agent-${agentData.name.replace(/\s+/g, '-').toLowerCase()}-${Date.now()}`;

      return {
        id: agentId,
        name: agentData.name,
        description: agentData.handoff_description || '',
        defaultModel: agentData.model || 'gpt-4',
        modelSettings: {
          tool_choice: agentData.model_settings?.tool_choice || 'auto',
          temperature: agentData.model_settings?.temperature || 0.7,
          max_tokens: agentData.model_settings?.max_tokens || 2048,
          ...agentData.model_settings,
        },
        systemPrompt: agentData.prompt,
        availableTools: agentData.tools || [],
        handoffNames: agentData.handoff_names || [],
        mcpServers: Array.isArray(agentData.mcp_server_names)
          ? agentData.mcp_server_names.map((name: string) => name)
          : [],
        guardrails: agentData.output_guardrails || [],
        historyStorage: (parsed.history_storage || 'sqlite') as HistoryStorageType,
      };
    });

    // Validate handoff references
    const agentNames = new Set(agents.map(a => a.name));
    agents.forEach(agent => {
      agent.handoffNames.forEach(handoffName => {
        if (!agentNames.has(handoffName)) {
          throw new Error(`Agent "${agent.name}" references unknown handoff "${handoffName}"`);
        }
      });
    });

    return {
      default_agent_name: parsed.default_agent_name,
      history_storage: (parsed.history_storage || 'sqlite') as HistoryStorageType,
      mcp_servers: parsed.mcp_servers || {},
      agents,
    };
  } catch (error) {
    if (error instanceof Error) {
      throw new Error(`Failed to parse agent YAML: ${error.message}`);
    }
    throw new Error('Failed to parse agent YAML: Unknown error');
  }
}

/**
 * Converts an AgentConfig object to YAML string
 * @param config The AgentConfig object to convert
 * @returns The YAML string representation
 */
export function agentConfigToYaml(config: AgentConfig): string {
  try {
    // Transform agents to match the expected YAML structure
    const yamlAgents = config.agents.map(agent => {
      // Extract MCP server names only (not full configs)
      const mcpServerNames = agent.mcpServers
        .map(server => {
          if (typeof server === 'string') {
            return server;
          } else {
            return server.name;
          }
        })
        .filter(name => name); // Remove any empty names

      const agentYaml: any = {
        name: agent.name,
        prompt: agent.systemPrompt, // Inline prompt as per PRD
        handoff_description: agent.description,
        model: agent.defaultModel,
        model_settings: {
          tool_choice: agent.modelSettings.tool_choice,
          ...(agent.modelSettings.temperature !== undefined && {
            temperature: agent.modelSettings.temperature,
          }),
          ...(agent.modelSettings.max_tokens !== undefined && {
            max_tokens: agent.modelSettings.max_tokens,
          }),
          // Include any other model settings
          ...Object.entries(agent.modelSettings).reduce(
            (acc, [key, value]) => {
              if (!['tool_choice', 'temperature', 'max_tokens'].includes(key)) {
                acc[key] = value;
              }
              return acc;
            },
            {} as Record<string, any>
          ),
        },
      };

      // Only include arrays if they have content
      if (agent.availableTools.length > 0) {
        agentYaml.tools = agent.availableTools;
      }

      if (mcpServerNames.length > 0) {
        agentYaml.mcp_server_names = mcpServerNames;
      }

      if (agent.handoffNames.length > 0) {
        agentYaml.handoff_names = agent.handoffNames;
      }

      if (agent.guardrails.length > 0) {
        agentYaml.output_guardrails = agent.guardrails;
      }

      return agentYaml;
    });

    const yamlObject: any = {
      default_agent_name: config.default_agent_name,
      history_storage: config.history_storage,
    };

    // Add mcp_servers section if it exists and has content
    if (config.mcp_servers && Object.keys(config.mcp_servers).length > 0) {
      yamlObject.mcp_servers = config.mcp_servers;
    }

    yamlObject.agents = yamlAgents;

    return yaml.dump(yamlObject, {
      sortKeys: false,
      lineWidth: -1,
      noRefs: true,
      quotingType: '"',
      forceQuotes: false,
    });
  } catch (error) {
    if (error instanceof Error) {
      throw new Error(`Failed to convert agent config to YAML: ${error.message}`);
    }
    throw new Error('Failed to convert agent config to YAML: Unknown error');
  }
}

/**
 * Validates an agent configuration
 * @param config The AgentConfig to validate
 * @returns An object with validation results
 */
export function validateAgentConfig(config: AgentConfig): {
  isValid: boolean;
  errors: string[];
  warnings: string[];
} {
  const errors: string[] = [];
  const warnings: string[] = [];

  // Check default agent exists
  if (!config.agents.find(a => a.name === config.default_agent_name)) {
    errors.push(`Default agent "${config.default_agent_name}" not found in agents list`);
  }

  // Check each agent
  config.agents.forEach(agent => {
    // Required fields
    if (!agent.name.trim()) {
      errors.push('Agent name cannot be empty');
    }

    if (!agent.systemPrompt.trim()) {
      errors.push(`Agent "${agent.name}" has empty system prompt`);
    }

    // Check handoff references
    agent.handoffNames.forEach(handoffName => {
      if (!config.agents.find(a => a.name === handoffName)) {
        errors.push(`Agent "${agent.name}" references unknown handoff "${handoffName}"`);
      }
    });

    // Warnings for best practices
    if (agent.availableTools.length === 0 && agent.handoffNames.length === 0) {
      warnings.push(`Agent "${agent.name}" has no tools or handoffs - it may not be very useful`);
    }

    if (agent.systemPrompt.length < 50) {
      warnings.push(
        `Agent "${agent.name}" has a very short system prompt - consider adding more detail`
      );
    }

    // Check for circular handoffs (simple check)
    const visited = new Set<string>();
    const checkCircular = (agentName: string, path: string[] = []): boolean => {
      if (path.includes(agentName)) {
        warnings.push(`Circular handoff detected: ${[...path, agentName].join(' → ')}`);
        return true;
      }

      if (visited.has(agentName)) return false;
      visited.add(agentName);

      const currentAgent = config.agents.find(a => a.name === agentName);
      if (!currentAgent) return false;

      for (const handoff of currentAgent.handoffNames) {
        checkCircular(handoff, [...path, agentName]);
      }

      return false;
    };

    if (!visited.has(agent.name)) {
      checkCircular(agent.name);
    }
  });

  // Check for isolated agents
  const agentsWithIncomingHandoffs = new Set<string>();
  config.agents.forEach(agent => {
    agent.handoffNames.forEach(handoff => {
      agentsWithIncomingHandoffs.add(handoff);
    });
  });

  config.agents.forEach(agent => {
    if (agent.name !== config.default_agent_name && !agentsWithIncomingHandoffs.has(agent.name)) {
      warnings.push(`Agent "${agent.name}" has no incoming handoffs and is not the default agent`);
    }
  });

  return {
    isValid: errors.length === 0,
    errors,
    warnings,
  };
}
