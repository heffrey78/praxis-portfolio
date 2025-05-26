import { Plugin, NodeType, IOType, ConfigField } from '../types';

// Define the structure of the GraphQL response based on the query and schema
// We use distinct types here to handle potential differences from the frontend types
interface GQLTypeInfo {
  name: string;
  description: string;
  type: string;
  jsonSchema: string | null; // GQL returns schema as a string or null
}

interface GQLConfigField {
  name: string;
  description: string;
  type: string;
  required: boolean;
  defaultValue: string | null; // GQL returns default value as string or null
}

interface GQLPlugin {
  type: string; // GQL returns type as string
  name: string;
  description: string;
  inputTypes: GQLTypeInfo[];
  outputTypes: GQLTypeInfo[];
  configFields: GQLConfigField[];
  // category: string; // Removed - Not in GQL Schema
}

// Pipeline-specific interfaces
interface GQLPipelineParam {
  name: string;
  required: boolean;
  description: string;
  type: string;
  default: string | null;
}

interface GQLPipelineStep {
  name: string;
  plugin: string;
  dependsOn: string[];
  failOnError: boolean;
}

interface GQLPipeline {
  id: string;
  name: string;
  description: string;
  params: GQLPipelineParam[];
  steps: GQLPipelineStep[];
}

// Agent-specific interfaces
interface GQLMcpServerConfig {
  name: string;
  type: string;
  url: string;
  cacheToolsList: boolean;
  config: Record<string, any>;
}

interface GQLAgent {
  id: string;
  name: string;
  description: string;
  isEntryPoint: boolean;
  defaultModel: string;
  modelSettings: Record<string, any>;
  availableTools: string[];
  guardrails: string[];
  mcpServers: string[];
  mcpServerConfigs: GQLMcpServerConfig[];
  handoffNames: string[];
  supportsStreaming: boolean;
  historyStorage: string;
  systemPrompt: string;
  promptFilename: string | null;
}

interface GraphQLResponse {
  data: {
    plugins?: GQLPlugin[];
    pipelines?: GQLPipeline[];
    agents?: GQLAgent[];
  };
  errors?: { message: string }[];
}

function getDefaultValueForType(type: string): any {
  switch (type.toLowerCase()) {
    case 'string':
    case 'text':
    case 'markdown':
      return '';
    case 'boolean':
      return false;
    case 'number':
    case 'integer':
    case 'float':
      return 0;
    case 'array':
      return [];
    case 'object':
      return {};
    default:
      return undefined;
  }
}

// Helper function to safely parse JSON schema string
const parseJsonSchema = (schemaString: string | null): Record<string, unknown> | null => {
  if (!schemaString) {
    return null;
  }
  try {
    return JSON.parse(schemaString);
  } catch (error) {
    console.error('Failed to parse JSON schema:', schemaString, error);
    return null; // Return null if parsing fails
  }
};

// Helper function to parse default value string
const parseDefaultValue = (value: any, type: string): any => {
  if (value === null || value === undefined) {
    return getDefaultValueForType(type);
  }

  let valueStr = String(value).trim();

  if (type === 'array') {
    // Attempt to convert Python-style list string to JSON-style array string
    if (valueStr.startsWith('[') && valueStr.endsWith(']') && valueStr.includes("'")) {
      try {
        // A more robust regex might be needed for complex cases,
        // but this handles simple lists of strings like ['a', 'b']
        valueStr = valueStr.replace(/'/g, '"');
      } catch (e) {
        console.warn(
          `[Plugin Fetcher] Could not convert Python-style list to JSON for value: ${valueStr}`,
          e
        );
        // Fallback to trying to parse original or return default
      }
    }
  }

  try {
    // For boolean, 'true'/'false' strings are common
    if (type === 'boolean') {
      if (valueStr.toLowerCase() === 'true') return true;
      if (valueStr.toLowerCase() === 'false') return false;
      // If it's already a boolean, JSON.parse will handle it.
    }
    // For numbers, JSON.parse will handle string representations
    if (type === 'integer' || type === 'float' || type === 'number') {
      const num = Number(valueStr);
      return isNaN(num) ? getDefaultValueForType(type) : num;
    }
    // For other types, try to parse as JSON if it looks like JSON, otherwise use as is for strings.
    if (
      (valueStr.startsWith('{') && valueStr.endsWith('}')) ||
      (valueStr.startsWith('[') && valueStr.endsWith(']'))
    ) {
      return JSON.parse(valueStr);
    }
    // If it's a string type and not JSON-like, return as is
    if (type === 'string' || type === 'text' || type === 'markdown') {
      return valueStr;
    }
    // If it's already a primitive that JSON.parse can handle (e.g. actual number, boolean from backend)
    if (typeof value !== 'string') {
      return value; // It might already be the correct type
    }
    // Fallback for other cases or if not clearly identifiable
    return getDefaultValueForType(type);
  } catch (error) {
    console.error(
      `[Plugin Fetcher] Failed to parse default value: ${valueStr} for type: ${type}. Error: ${error}`
    );
    return getDefaultValueForType(type);
  }
};

// Helper function to map GQL types to frontend types
const mapGQLPluginToPlugin = (gqlPlugin: GQLPlugin): Plugin => {
  // Special case mapping for flow-related plugins based on name
  let nodeType: NodeType;

  if (gqlPlugin.type === 'flow') {
    // Map flow plugins to appropriate NodeType based on name
    if (gqlPlugin.name === 'loop_controller') {
      nodeType = NodeType.FlowLoop;
    } else if (gqlPlugin.name === 'condition_if') {
      nodeType = NodeType.FlowConditional;
    } else {
      // Default for other flow types with warning
      console.warn(`[Plugin Fetcher] Unknown flow plugin type: ${gqlPlugin.name}`);
      nodeType = NodeType.FlowConditional;
    }
  } else {
    // Standard mapping for non-flow types
    if (Object.values(NodeType).includes(gqlPlugin.type as NodeType)) {
      nodeType = gqlPlugin.type as NodeType;
    } else {
      console.warn(
        `[Plugin Fetcher] Unknown plugin type '${gqlPlugin.type}' for plugin '${gqlPlugin.name}'. Defaulting to Transform.`
      );
      nodeType = NodeType.Transform;
    }
  }

  let finalInputTypes = gqlPlugin.inputTypes.map(
    (io): IOType => ({
      name: io.name,
      description: io.description,
      type: io.type,
      jsonSchema: parseJsonSchema(io.jsonSchema),
    })
  );

  let finalOutputTypes = gqlPlugin.outputTypes.map(
    (io): IOType => ({
      name: io.name,
      description: io.description,
      type: io.type,
      jsonSchema: parseJsonSchema(io.jsonSchema),
    })
  );

  // Override for condition_if plugin outputs
  if (gqlPlugin.name === 'condition_if') {
    finalOutputTypes = [
      {
        name: 'true',
        description: 'Output if the condition evaluates to true',
        type: 'boolean',
        jsonSchema: null,
      },
      {
        name: 'false',
        description: 'Output if the condition evaluates to false',
        type: 'boolean',
        jsonSchema: null,
      },
    ];
  }

  // Override for display_message plugin inputs
  if (gqlPlugin.name === 'display_message') {
    finalInputTypes = [
      {
        name: 'message',
        description: 'Message to display',
        type: 'string',
        jsonSchema: null,
      },
    ];
  }

  // Map the GQLPlugin fields to the frontend Plugin interface
  return {
    // Map basic fields
    type: nodeType,
    name: gqlPlugin.name,
    description: gqlPlugin.description,

    // Map input/output types with schema parsing
    inputTypes: finalInputTypes,
    outputTypes: finalOutputTypes,

    // Map config fields with default value parsing
    configFields: gqlPlugin.configFields.map(
      (cf): ConfigField => ({
        name: cf.name,
        description: cf.description,
        type: cf.type,
        required: cf.required,
        default: parseDefaultValue(cf.defaultValue, cf.type),
      })
    ),

    // Use the appropriate category based on plugin type
    category: gqlPlugin.type === 'flow' ? 'flow' : gqlPlugin.type,
  };
};

// Helper function to map GQL pipelines to frontend Plugin interface
const mapGQLPipelineToPlugin = (gqlPipeline: GQLPipeline): Plugin => {
  // Convert pipeline params to config fields
  const configFields: ConfigField[] = gqlPipeline.params.map(param => ({
    name: param.name,
    description: param.description,
    type: param.type,
    required: param.required,
    default: parseDefaultValue(param.default, param.type),
  }));

  // Pipelines are treated as composite/transform nodes
  // For input/output types, we'll need to analyze the pipeline steps
  // For now, we'll create generic input/output types
  const inputTypes: IOType[] = [
    {
      name: 'input',
      description: 'Pipeline input data',
      type: 'any',
      jsonSchema: null,
    },
  ];

  const outputTypes: IOType[] = [
    {
      name: 'output',
      description: 'Pipeline output data',
      type: 'any',
      jsonSchema: null,
    },
  ];

  return {
    type: NodeType.Pipeline, // Pipelines have their own type
    name: gqlPipeline.name,
    description: gqlPipeline.description,
    inputTypes,
    outputTypes,
    configFields,
    category: 'pipeline', // Special category for pipelines
  };
};

// Helper function to map GQL agents to frontend Plugin interface
const mapGQLAgentToPlugin = (gqlAgent: GQLAgent): Plugin => {
  // Convert agent properties to config fields
  const configFields: ConfigField[] = [
    {
      name: 'defaultModel',
      description: 'Default model for the agent',
      type: 'string',
      required: true,
      default: gqlAgent.defaultModel,
    },
    {
      name: 'systemPrompt',
      description: 'System prompt for the agent',
      type: 'string',
      required: true,
      default: gqlAgent.systemPrompt,
    },
    {
      name: 'historyStorage',
      description: 'History storage type',
      type: 'string',
      required: false,
      default: gqlAgent.historyStorage,
    },
    {
      name: 'supportsStreaming',
      description: 'Whether the agent supports streaming',
      type: 'boolean',
      required: false,
      default: gqlAgent.supportsStreaming,
    },
  ];

  // Agents have generic input/output for now
  const inputTypes: IOType[] = [
    {
      name: 'input',
      description: 'Agent input data',
      type: 'any',
      jsonSchema: null,
    },
  ];

  const outputTypes: IOType[] = [
    {
      name: 'output',
      description: 'Agent output data',
      type: 'any',
      jsonSchema: null,
    },
  ];

  return {
    type: NodeType.Agent, // Agents have their own type
    name: gqlAgent.name,
    description: gqlAgent.description,
    inputTypes,
    outputTypes,
    configFields,
    category: 'agent', // Special category for agents
    // Include the full agent data for loading the agent graph
    agentData: {
      id: gqlAgent.id,
      handoffNames: gqlAgent.handoffNames,
      defaultModel: gqlAgent.defaultModel,
      systemPrompt: gqlAgent.systemPrompt,
      availableTools: gqlAgent.availableTools,
    },
  };
};

export const fetchPluginsFromGraphQL = async (): Promise<Plugin[]> => {
  const query = `
    query plugins {
      plugins {
        type
        name
        description
        # category # Removed category
        inputTypes {
          name
          description
          type
          jsonSchema
        }
        outputTypes {
          name
          description
          type
          jsonSchema
        }
        configFields {
          name
          description
          type # Added type needed for default value parsing
          required
          defaultValue
        }
      }
    }
  `;

  try {
    const response = await fetch('http://localhost:8080/graphql', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({ query }),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const result: GraphQLResponse = await response.json();

    if (result.errors) {
      console.error('GraphQL Errors:', result.errors);
      throw new Error(`GraphQL errors: ${result.errors.map(e => e.message).join(', ')}`);
    }

    if (!result.data || !result.data.plugins) {
      console.error('GraphQL response missing data.plugins:', result);
      throw new Error('Invalid GraphQL response structure.');
    }

    // Map the GQL response to the frontend Plugin type
    const plugins = result.data.plugins.map(mapGQLPluginToPlugin);
    console.log('[Plugin Fetcher] Fetched and mapped plugins:', plugins);
    return plugins;
  } catch (error) {
    console.error('Failed to fetch plugins from GraphQL:', error);
    // Return an empty array or re-throw, depending on desired error handling
    // Returning empty allows fallback to hardcoded data
    return [];
  }
};

export const fetchPipelinesFromGraphQL = async (): Promise<Plugin[]> => {
  const query = `
    query pipelines {
      pipelines {
        id
        name
        description
        params {
          name
          required
          description
          type
          default
        }
        steps {
          name
          plugin
          dependsOn
          failOnError
        }
      }
    }
  `;

  try {
    const response = await fetch('http://localhost:8080/graphql', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({ query }),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const result: GraphQLResponse = await response.json();

    if (result.errors) {
      console.error('GraphQL Errors:', result.errors);
      throw new Error(`GraphQL errors: ${result.errors.map(e => e.message).join(', ')}`);
    }

    if (!result.data || !result.data.pipelines) {
      console.error('GraphQL response missing data.pipelines:', result);
      throw new Error('Invalid GraphQL response structure.');
    }

    // Map the GQL response to the frontend Plugin type
    const pipelines = result.data.pipelines.map(mapGQLPipelineToPlugin);
    console.log('[Pipeline Fetcher] Fetched and mapped pipelines:', pipelines);
    return pipelines;
  } catch (error) {
    console.error('Failed to fetch pipelines from GraphQL:', error);
    // Return an empty array or re-throw, depending on desired error handling
    return [];
  }
};

export const fetchAgentsFromGraphQL = async (): Promise<Plugin[]> => {
  const query = `
    query agents {
      agents {
        id
        name
        description
        isEntryPoint
        defaultModel
        modelSettings
        availableTools
        guardrails
        mcpServers
        mcpServerConfigs {
          name
          type
          url
          cacheToolsList
          config
        }
        handoffNames
        supportsStreaming
        historyStorage
        systemPrompt
        promptFilename
      }
    }
  `;

  try {
    const response = await fetch('http://localhost:8080/graphql', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({ query }),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const result: GraphQLResponse = await response.json();

    if (result.errors) {
      console.error('GraphQL Errors:', result.errors);
      throw new Error(`GraphQL errors: ${result.errors.map(e => e.message).join(', ')}`);
    }

    if (!result.data || !result.data.agents) {
      console.error('GraphQL response missing data.agents:', result);
      throw new Error('Invalid GraphQL response structure.');
    }

    // Map the GQL response to the frontend Plugin type
    const agents = result.data.agents.map(mapGQLAgentToPlugin);
    console.log('[Agent Fetcher] Fetched and mapped agents:', agents);
    return agents;
  } catch (error) {
    console.error('Failed to fetch agents from GraphQL:', error);
    // Return an empty array or re-throw, depending on desired error handling
    return [];
  }
};

// Fetch only entry point agents (for toolbox in pipeline mode)
export const fetchEntryPointAgentsFromGraphQL = async (): Promise<Plugin[]> => {
  const query = `
    query agents {
      agents {
        id
        name
        description
        isEntryPoint
        defaultModel
        modelSettings
        availableTools
        guardrails
        mcpServers
        mcpServerConfigs {
          name
          type
          url
          cacheToolsList
          config
        }
        handoffNames
        supportsStreaming
        historyStorage
        systemPrompt
        promptFilename
      }
    }
  `;

  try {
    const response = await fetch('http://localhost:8080/graphql', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({ query }),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const result: GraphQLResponse = await response.json();

    if (result.errors) {
      console.error('GraphQL Errors:', result.errors);
      throw new Error(`GraphQL errors: ${result.errors.map(e => e.message).join(', ')}`);
    }

    if (!result.data || !result.data.agents) {
      console.error('GraphQL response missing data.agents:', result);
      throw new Error('Invalid GraphQL response structure.');
    }

    // Filter to only entry point agents and map to Plugin interface
    const entryPointAgents = result.data.agents
      .filter(agent => agent.isEntryPoint)
      .map(mapGQLAgentToPlugin);

    console.log(
      '[Entry Point Agent Fetcher] Fetched and mapped entry point agents:',
      entryPointAgents
    );
    return entryPointAgents;
  } catch (error) {
    console.error('Failed to fetch entry point agents from GraphQL:', error);
    return [];
  }
};

// Combined function to fetch plugins, pipelines, and entry point agents (for toolbox)
export const fetchAllFromGraphQL = async (): Promise<Plugin[]> => {
  try {
    const [plugins, pipelines, entryPointAgents] = await Promise.all([
      fetchPluginsFromGraphQL(),
      fetchPipelinesFromGraphQL(),
      fetchEntryPointAgentsFromGraphQL(), // Only entry point agents for toolbox
    ]);

    const combined = [...plugins, ...pipelines, ...entryPointAgents];
    console.log('[Combined Fetcher] Fetched plugins, pipelines, and entry point agents:', {
      pluginCount: plugins.length,
      pipelineCount: pipelines.length,
      entryPointAgentCount: entryPointAgents.length,
      totalCount: combined.length,
    });

    return combined;
  } catch (error) {
    console.error(
      'Failed to fetch plugins, pipelines, and entry point agents from GraphQL:',
      error
    );
    return [];
  }
};

// Fetch full agent configuration including all connected agents
export const fetchFullAgentConfiguration = async (
  agentName: string
): Promise<{
  agents: GQLAgent[];
  defaultAgentName: string;
} | null> => {
  const query = `
    query agents {
      agents {
        id
        name
        description
        isEntryPoint
        defaultModel
        modelSettings
        availableTools
        guardrails
        mcpServers
        mcpServerConfigs {
          name
          type
          url
          cacheToolsList
          config
        }
        handoffNames
        supportsStreaming
        historyStorage
        systemPrompt
        promptFilename
      }
    }
  `;

  try {
    const response = await fetch('http://localhost:8080/graphql', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({ query }),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const result: GraphQLResponse = await response.json();

    if (result.errors) {
      console.error('GraphQL Errors:', result.errors);
      throw new Error(`GraphQL errors: ${result.errors.map(e => e.message).join(', ')}`);
    }

    if (!result.data || !result.data.agents) {
      console.error('GraphQL response missing data.agents:', result);
      throw new Error('Invalid GraphQL response structure.');
    }

    // Find the requested agent
    const targetAgent = result.data.agents.find(agent => agent.name === agentName);
    if (!targetAgent) {
      console.error(`Agent "${agentName}" not found`);
      return null;
    }

    // Collect all connected agents
    const connectedAgentNames = new Set<string>();
    const agentsToProcess = [targetAgent.name];

    while (agentsToProcess.length > 0) {
      const currentAgentName = agentsToProcess.pop()!;
      if (connectedAgentNames.has(currentAgentName)) continue;

      connectedAgentNames.add(currentAgentName);

      const currentAgent = result.data.agents.find(a => a.name === currentAgentName);
      if (currentAgent) {
        // Add agents this one hands off to
        currentAgent.handoffNames.forEach(name => {
          if (!connectedAgentNames.has(name)) {
            agentsToProcess.push(name);
          }
        });

        // Add agents that hand off to this one
        result.data.agents.forEach(agent => {
          if (
            agent.handoffNames.includes(currentAgentName) &&
            !connectedAgentNames.has(agent.name)
          ) {
            agentsToProcess.push(agent.name);
          }
        });
      }
    }

    // Filter to only connected agents
    const connectedAgents = result.data.agents.filter(agent => connectedAgentNames.has(agent.name));

    return {
      agents: connectedAgents,
      defaultAgentName: targetAgent.name,
    };
  } catch (error) {
    console.error('Failed to fetch full agent configuration:', error);
    return null;
  }
};
