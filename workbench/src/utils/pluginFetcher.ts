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

interface GraphQLResponse {
  data: {
    plugins: GQLPlugin[];
  };
  errors?: { message: string }[];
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
const parseDefaultValue = (valueString: string | null, fieldType: string): unknown | undefined => {
  if (valueString === null || valueString === undefined) {
    return undefined;
  }
  try {
    // Attempt to parse based on expected type (simple cases)
    switch (fieldType) {
      case 'number': {
        const num = parseFloat(valueString);
        return isNaN(num) ? valueString : num; // Return string if not a valid number
      }
      case 'boolean':
        if (valueString.toLowerCase() === 'true') return true;
        if (valueString.toLowerCase() === 'false') return false;
        return valueString; // Return string if not 'true' or 'false'
      case 'object':
      case 'array':
        return JSON.parse(valueString); // Assume valid JSON for object/array defaults
      default: // string or other types
        return valueString;
    }
  } catch (error) {
    console.error(`Failed to parse default value '${valueString}' for type '${fieldType}':`, error);
    // Return a sensible fallback based on type if parsing fails
    if (fieldType === 'array') {
      return [];
    } else if (fieldType === 'object') {
      return {};
    }
    return valueString; // Return the original string for other types if parsing fails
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
