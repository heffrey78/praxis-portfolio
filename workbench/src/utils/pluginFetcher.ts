import { Plugin, NodeType, IOType, ConfigField } from "../types";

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
const parseJsonSchema = (
  schemaString: string | null
): Record<string, unknown> | null => {
  if (!schemaString) {
    return null;
  }
  try {
    return JSON.parse(schemaString);
  } catch (error) {
    console.error("Failed to parse JSON schema:", schemaString, error);
    return null; // Return null if parsing fails
  }
};

// Helper function to parse default value string
const parseDefaultValue = (
  valueString: string | null,
  fieldType: string
): unknown | undefined => {
  if (valueString === null || valueString === undefined) {
    return undefined;
  }
  try {
    // Attempt to parse based on expected type (simple cases)
    switch (fieldType) {
      case "number": {
        const num = parseFloat(valueString);
        return isNaN(num) ? valueString : num; // Return string if not a valid number
      }
      case "boolean":
        if (valueString.toLowerCase() === "true") return true;
        if (valueString.toLowerCase() === "false") return false;
        return valueString; // Return string if not 'true' or 'false'
      case "object":
      case "array":
        return JSON.parse(valueString); // Assume valid JSON for object/array defaults
      default: // string or other types
        return valueString;
    }
  } catch (error) {
    console.error(
      `Failed to parse default value '${valueString}' for type '${fieldType}':`,
      error
    );
    return valueString; // Return the original string if parsing fails
  }
};

// Helper function to map GQL types to frontend types
const mapGQLPluginToPlugin = (gqlPlugin: GQLPlugin): Plugin => {
  // Basic validation/casting for NodeType
  const nodeType = Object.values(NodeType).includes(gqlPlugin.type as NodeType)
    ? (gqlPlugin.type as NodeType)
    : NodeType.Transform; // Default or throw error?

  if (!Object.values(NodeType).includes(gqlPlugin.type as NodeType)) {
    console.warn(
      `[Plugin Fetcher] Unknown plugin type '${gqlPlugin.type}' for plugin '${gqlPlugin.name}'. Defaulting to '${nodeType}'.`
    );
  }

  // Map the GQLPlugin fields to the frontend Plugin interface
  return {
    // Map basic fields
    type: nodeType,
    name: gqlPlugin.name,
    description: gqlPlugin.description,

    // Map input/output types with schema parsing
    inputTypes: gqlPlugin.inputTypes.map(
      (io): IOType => ({
        name: io.name,
        description: io.description,
        type: io.type,
        jsonSchema: parseJsonSchema(io.jsonSchema),
      })
    ),
    outputTypes: gqlPlugin.outputTypes.map(
      (io): IOType => ({
        name: io.name,
        description: io.description,
        type: io.type,
        jsonSchema: parseJsonSchema(io.jsonSchema),
      })
    ),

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

    // Derive category from the plugin type string
    category: gqlPlugin.type, // Use the type string as the category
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
    const response = await fetch("http://localhost:8080/graphql", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify({ query }),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const result: GraphQLResponse = await response.json();

    if (result.errors) {
      console.error("GraphQL Errors:", result.errors);
      throw new Error(
        `GraphQL errors: ${result.errors.map((e) => e.message).join(", ")}`
      );
    }

    if (!result.data || !result.data.plugins) {
      console.error("GraphQL response missing data.plugins:", result);
      throw new Error("Invalid GraphQL response structure.");
    }

    // Map the GQL response to the frontend Plugin type
    const plugins = result.data.plugins.map(mapGQLPluginToPlugin);
    console.log("[Plugin Fetcher] Fetched and mapped plugins:", plugins);
    return plugins;
  } catch (error) {
    console.error("Failed to fetch plugins from GraphQL:", error);
    // Return an empty array or re-throw, depending on desired error handling
    // Returning empty allows fallback to hardcoded data
    return [];
  }
};
