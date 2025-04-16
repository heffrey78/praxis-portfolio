import { Node, Edge } from "reactflow";
import * as yaml from "js-yaml";
import { Plugin } from "../types";
import { ParsedWorkflowYaml, WorkflowParam, WorkflowStep } from "./types";
import { useWorkflowStore } from "../store/workflowStore";

/**
 * Finds the best matching handles between two nodes based on YAML dependency.
 * Heuristic: Prioritize name match, then first compatible type match.
 */
function findBestHandleMatch(
  sourceNode: Node<Plugin>,
  targetNode: Node<Plugin>
): { sourceHandle: string | null; targetHandle: string | null } {
  const sourceOutputs = sourceNode.data.outputTypes || [];
  const targetInputs = targetNode.data.inputTypes || [];

  // 1. Prioritize direct name match
  for (const output of sourceOutputs) {
    for (const input of targetInputs) {
      if (output.name === input.name) {
        // Check for basic type compatibility (or unknown/any)
        if (
          output.type === input.type ||
          input.type === "unknown" ||
          output.type === "unknown" ||
          input.type === "any"
        ) {
          return {
            sourceHandle: `output-${output.name}`,
            targetHandle: `input-${input.name}`,
          };
        }
      }
    }
  }

  // 2. Fallback to first compatible type match
  for (const output of sourceOutputs) {
    for (const input of targetInputs) {
      if (
        output.type === input.type ||
        input.type === "unknown" ||
        output.type === "unknown" ||
        input.type === "any"
      ) {
        return {
          sourceHandle: `output-${output.name}`,
          targetHandle: `input-${input.name}`,
        };
      }
    }
  }

  // 3. No match found
  console.warn(
    `Could not find compatible handles between ${sourceNode.id} and ${targetNode.id}`
  );
  return { sourceHandle: null, targetHandle: null };
}

/**
 * Converts parsed YAML workflow data into React Flow nodes and edges.
 */
export function convertYamlToReactFlow(
  parsedYaml: ParsedWorkflowYaml,
  availablePlugins: Plugin[]
): { nodes: Node<Plugin>[]; edges: Edge[] } {
  const nodes: Node<Plugin>[] = [];
  const edges: Edge[] = [];
  const nodeMap = new Map<string, Node<Plugin>>();

  // Create Nodes
  for (const step of parsedYaml.steps) {
    const pluginDefinition = availablePlugins.find(
      (p) => p.name === step.plugin
    );
    if (!pluginDefinition) {
      console.warn(
        `Plugin definition not found for step: ${step.name} (plugin: ${step.plugin}). Skipping node.`
      );
      continue;
    }

    const newNode: Node<Plugin> = {
      id: step.name, // Use YAML step name as node ID
      type: "plugin", // Assuming all are plugin nodes
      position: { x: 0, y: 0 }, // Position will be set by layout
      data: { ...pluginDefinition }, // Embed plugin definition
      // We can add fail_on_error here if needed later: failOnError: step.fail_on_error ?? true
    };
    nodes.push(newNode);
    nodeMap.set(newNode.id, newNode);
  }

  // Create Edges based on depends_on and handle matching
  for (const step of parsedYaml.steps) {
    const targetNode = nodeMap.get(step.name);
    if (!targetNode) continue; // Node might have been skipped if plugin def was missing

    for (const dependencyName of step.depends_on) {
      const sourceNode = nodeMap.get(dependencyName);
      if (!sourceNode) {
        console.warn(
          `Dependency source step "${dependencyName}" not found for step "${step.name}". Skipping edge.`
        );
        continue;
      }

      const { sourceHandle, targetHandle } = findBestHandleMatch(
        sourceNode,
        targetNode
      );

      if (sourceHandle && targetHandle) {
        const edgeId = `${sourceNode.id}-${sourceHandle}-${targetNode.id}-${targetHandle}`;
        const newEdge: Edge = {
          id: edgeId,
          source: sourceNode.id,
          target: targetNode.id,
          sourceHandle: sourceHandle,
          targetHandle: targetHandle,
          type: "smoothstep", // Default type
          animated: true, // Default animation
          // Label could be sourceHandle name, but might clutter UI
          // label: sourceHandle.replace('output-', ''),
        };
        edges.push(newEdge);
      } else {
        console.warn(
          `Failed to create edge between "${dependencyName}" and "${step.name}" due to handle mismatch.`
        );
      }
    }
  }

  return { nodes, edges };
}

/**
 * Converts React Flow nodes and edges back into a YAML string.
 */
export function convertReactFlowToYaml(
  nodes: Node<Plugin>[],
  edges: Edge[]
): string {
  const workflowMetadata = useWorkflowStore.getState();

  // --- Parameter Generation --- //
  const targetHandles = new Set(edges.map((e) => e.targetHandle)); // Collect all connected target handles
  const sourceNodes = nodes.filter(
    (node) => !edges.some((edge) => edge.target === node.id)
  );
  const params: WorkflowParam[] = [];
  const addedParamNames = new Set<string>(); // Prevent duplicate param names

  sourceNodes.forEach((node) => {
    (node.data.inputTypes || []).forEach((input) => {
      const inputHandleId = `input-${input.name}`;
      // If an input on a source node is NOT connected, treat it as a required workflow parameter
      if (
        !targetHandles.has(inputHandleId) &&
        !addedParamNames.has(input.name)
      ) {
        params.push({
          name: input.name,
          required: true, // Assume unconnected source inputs are required
          description: input.description || `Input for ${node.data.name}`, // Use input description or generate one
          type: input.type,
        });
        addedParamNames.add(input.name);
      }
    });
    // Also consider required config fields on source nodes? Maybe later.
  });
  // --- End Parameter Generation --- //

  const steps: WorkflowStep[] = nodes.map((node) => {
    const dependencies = edges
      .filter((edge) => edge.target === node.id)
      .map((edge) => edge.source) // Get the IDs of source nodes
      .filter((value, index, self) => self.indexOf(value) === index);

    return {
      name: node.id,
      plugin: node.data.name,
      depends_on: dependencies, // Already an array
      fail_on_error: true, // Defaulting to true
    };
  });

  const yamlObject: Omit<ParsedWorkflowYaml, "steps"> & {
    steps: WorkflowStep[];
    params?: WorkflowParam[];
  } = {
    id: workflowMetadata.workflowId ?? `generated-${Date.now()}`,
    name: workflowMetadata.workflowName ?? "Exported Workflow",
    description:
      workflowMetadata.workflowDescription ??
      "Workflow exported from workbench",
    params: params.length > 0 ? params : undefined, // Only include params if any exist
    steps: steps,
  };

  try {
    let yamlString = yaml.dump(yamlObject, {
      indent: 2,
      noRefs: true, // Avoid YAML references for cleaner output
      sortKeys: (a, b) => {
        // Custom sort: id, name, desc, params, steps
        const order = ["id", "name", "description", "params", "steps"];
        return order.indexOf(a) - order.indexOf(b);
      },
    });

    // --- Manual Formatting for Line Breaks --- //
    // Add newline before params if it exists
    if (yamlObject.params) {
      yamlString = yamlString.replace(/^params:/m, "\nparams:");
    }
    // Add newline before steps
    yamlString = yamlString.replace(/^steps:/m, "\nsteps:");
    // Add newline before each step item (except the first)
    yamlString = yamlString.replace(
      /(\n {2}- name:.*)(\n {2}- name:)/g,
      "$1\n$2"
    );
    // --- End Manual Formatting --- //

    return yamlString;
  } catch (e) {
    console.error("Error generating YAML:", e);
    return "# Error generating YAML";
  }
}
