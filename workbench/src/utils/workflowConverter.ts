import { Node, Edge } from 'reactflow';
import * as yaml from 'js-yaml';
import { Plugin, IOType } from '../types';
import { ParsedWorkflowYaml, WorkflowParam, WorkflowStep } from './types';
import { useWorkflowStore } from '../store/workflowStore';

// --- SCORING CONSTANTS FOR INTELLIGENT HANDLE MATCHING ---
const SCORE_WEIGHTS = {
  // Compatibility (Base)
  TYPE_COMPATIBILITY_FACTOR: 25,

  // Name Matching
  NAME_EXACT_MATCH: 45,
  NAME_KEYWORD_SHARED_MAJOR: 20,
  NAME_KEYWORD_SHARED_MINOR: 10,
  NAME_PRIMARY_PORT_KEYWORD: 12,
  NAME_SUBSTRING_MATCH: 8,

  // Data Nature & Semantic Type
  DATA_NATURE_EXACT_MATCH: 55,
  DATA_NATURE_COMPATIBLE_STRONG: 30,
  DATA_NATURE_COMPATIBLE_WEAK: 10,
  DATA_NATURE_MISMATCH_PENALTY: -40,

  // Description & Metadata
  DESCRIPTION_KEYWORD_SHARED: 3,
  DESCRIPTION_MAX_SCORE: 15,

  // Heuristics
  PRIMARY_PORT_HEURISTIC_BOOST: 8,

  // Threshold
  MINIMUM_CONFIDENCE_SCORE: 20, // Connections below this score will not be made automatically
};

// Helper type for PortInfo with its pre-calculated nature
type PortInfoWithNature = IOType & { nature: string };

// --- HELPER FUNCTIONS FOR INTELLIGENT HANDLE MATCHING ---

/**
 * Determines the semantic nature of a port's data.
 */
function determineDataNature(port: IOType): string {
  const nameLower = port.name.toLowerCase();
  const schemaFormat =
    typeof port.jsonSchema?.format === 'string' ? port.jsonSchema.format.toLowerCase() : undefined;
  if (schemaFormat) {
    if (schemaFormat.includes('path') || schemaFormat.includes('file')) return 'FILE_PATH';
    if (schemaFormat.includes('uri') || schemaFormat.includes('url')) return 'URI';
    if (schemaFormat.includes('binary') || schemaFormat.includes('octet-stream'))
      return 'BINARY_DATA';
    if (
      ['date-time', 'date', 'time', 'email', 'uuid', 'hostname', 'ipv4', 'ipv6'].includes(
        schemaFormat
      )
    )
      return 'FORMATTED_STRING_SPECIFIC';
  }

  if (
    nameLower.includes('_path') ||
    nameLower.endsWith('path') ||
    nameLower.startsWith('path_') ||
    nameLower.endsWith('filepath') ||
    nameLower.startsWith('filepath_')
  )
    return 'FILE_PATH';
  if (nameLower.includes('_url') || nameLower.endsWith('url') || nameLower.startsWith('url_'))
    return 'URI';
  if ((nameLower.includes('content') || nameLower.includes('text')) && port.type === 'string')
    return 'TEXT_CONTENT_STRING';

  const schemaType =
    typeof port.jsonSchema?.type === 'string' ? port.jsonSchema.type.toLowerCase() : undefined;
  if (port.type === 'object' || schemaType === 'object') return 'DATA_OBJECT';
  if (port.type === 'array' || schemaType === 'array') return 'DATA_ARRAY';
  if (port.type === 'number' || schemaType === 'number' || schemaType === 'integer')
    return 'NUMERIC';
  if (port.type === 'boolean' || schemaType === 'boolean') return 'BOOLEAN';
  if (port.type === 'string') return 'GENERIC_STRING';

  return 'UNKNOWN_NATURE';
}

/**
 * Calculates the quality of type compatibility between an output and input port.
 * Returns a score from 0 (incompatible) to 1 (perfect match).
 */
function getTypeCompatibilityQuality(
  outPort: PortInfoWithNature,
  inPort: PortInfoWithNature
): number {
  const outType = outPort.type.toLowerCase();
  const inType = inPort.type.toLowerCase();
  const outSchemaType =
    typeof outPort.jsonSchema?.type === 'string'
      ? outPort.jsonSchema.type.toLowerCase()
      : undefined;
  const inSchemaType =
    typeof inPort.jsonSchema?.type === 'string' ? inPort.jsonSchema.type.toLowerCase() : undefined;

  if (inType === 'any' || outType === 'any') return 0.8;
  if (inType === 'unknown' || outType === 'unknown') return 0.7;

  if (outType === inType) {
    if (outType === 'string') {
      const outFormat =
        typeof outPort.jsonSchema?.format === 'string'
          ? outPort.jsonSchema.format.toLowerCase()
          : undefined;
      const inFormat =
        typeof inPort.jsonSchema?.format === 'string'
          ? inPort.jsonSchema.format.toLowerCase()
          : undefined;
      if (outFormat && inFormat && outFormat === inFormat) return 1.0; // String with same specific format
      if (
        (outFormat && !inFormat) ||
        (!outFormat && inFormat) ||
        (outFormat && inFormat && outFormat !== inFormat)
      )
        return 0.5; // String format mismatch/partial
      // If both are generic strings or their schema types imply structured data
      if (
        (!outFormat && !inFormat) ||
        (outSchemaType === 'object' && inSchemaType === 'object') ||
        (outSchemaType === 'array' && inSchemaType === 'array')
      )
        return 0.9;
      return 0.7; // Generic string to generic string with some uncertainty
    }
    if (
      outType === 'object' ||
      outType === 'array' ||
      outType === 'number' ||
      outType === 'boolean'
    )
      return 1.0; // Direct match for structured/primitive types
  }

  // Check schema types if IO types differ but might be compatible (e.g. IOType 'string' but schema 'object')
  if (outSchemaType && inSchemaType && outSchemaType === inSchemaType) {
    if (outSchemaType === 'object' || outSchemaType === 'array') return 0.9; // Stringified object/array to same
  }

  // Allow object/array to be passed as a string (e.g., stringified JSON) to a generic string input
  if (
    (outPort.nature === 'DATA_OBJECT' || outPort.nature === 'DATA_ARRAY') &&
    inPort.nature === 'GENERIC_STRING'
  )
    return 0.4;

  return 0; // Incompatible
}

const MAJOR_NAME_KEYWORDS = [
  'data',
  'content',
  'value',
  'result',
  'payload',
  'extracted',
  'output',
  'input',
  'object',
  'list',
  'items',
  'item',
  'text',
];
const MINOR_NAME_KEYWORDS = [
  'path',
  'url',
  'uri',
  'id',
  'name',
  'type',
  'key',
  'info',
  'detail',
  'message',
];
const PRIMARY_PORT_NAME_PATTERNS = [
  'output',
  'result',
  'out',
  'main_out',
  'primary_output',
  'input',
  'in',
  'value',
  'main_in',
  'primary_input',
  'data',
];

/**
 * Calculates a score based on name similarity of ports.
 */
function calculateNameSimilarityScore(outNameRaw: string, inNameRaw: string): number {
  const normalize = (name: string) =>
    name
      .toLowerCase()
      .replace(/^(input|output)_|_(port|handle|value)$/g, '')
      .replace(/[\W_]+/g, ' ')
      .trim();
  const outName = normalize(outNameRaw);
  const inName = normalize(inNameRaw);

  let score = 0;
  if (outName === inName) return SCORE_WEIGHTS.NAME_EXACT_MATCH;

  const outTokens = new Set(outName.split(' '));
  const inTokens = new Set(inName.split(' '));

  MAJOR_NAME_KEYWORDS.forEach(keyword => {
    if (outTokens.has(keyword) && inTokens.has(keyword))
      score += SCORE_WEIGHTS.NAME_KEYWORD_SHARED_MAJOR;
  });
  MINOR_NAME_KEYWORDS.forEach(keyword => {
    if (outTokens.has(keyword) && inTokens.has(keyword))
      score += SCORE_WEIGHTS.NAME_KEYWORD_SHARED_MINOR;
  });

  PRIMARY_PORT_NAME_PATTERNS.forEach(pattern => {
    if (outName.includes(pattern) && inName.includes(pattern)) {
      // Simplified check
      score += SCORE_WEIGHTS.NAME_PRIMARY_PORT_KEYWORD / 2; // Half for pattern inclusion
    }
  });
  if (PRIMARY_PORT_NAME_PATTERNS.includes(outName) && PRIMARY_PORT_NAME_PATTERNS.includes(inName)) {
    score += SCORE_WEIGHTS.NAME_PRIMARY_PORT_KEYWORD; // Full for exact primary pattern match
  }

  // Substring match (if one name contains the other, and it's significant)
  if (outName.includes(inName) && inName.length > 3) score += SCORE_WEIGHTS.NAME_SUBSTRING_MATCH;
  else if (inName.includes(outName) && outName.length > 3)
    score += SCORE_WEIGHTS.NAME_SUBSTRING_MATCH;

  return Math.min(score, SCORE_WEIGHTS.NAME_EXACT_MATCH); // Cap at exact match score
}

/**
 * Calculates a score based on how well data natures match.
 */
function calculateDataNatureMatchScore(
  outNature: string,
  inNature: string,
  compatibilityQuality: number
): number {
  if (outNature === 'UNKNOWN_NATURE' || inNature === 'UNKNOWN_NATURE') return 0;

  if (outNature === inNature) {
    if (
      ['DATA_OBJECT', 'DATA_ARRAY', 'FILE_PATH', 'URI', 'TEXT_CONTENT_STRING'].includes(outNature)
    ) {
      return SCORE_WEIGHTS.DATA_NATURE_EXACT_MATCH;
    }
    return SCORE_WEIGHTS.DATA_NATURE_COMPATIBLE_STRONG; // Exact match for other less specific natures
  }

  // Compatible but different natures
  if (
    (outNature === 'DATA_OBJECT' || outNature === 'DATA_ARRAY') &&
    inNature === 'GENERIC_STRING' &&
    compatibilityQuality > 0.3
  ) {
    return SCORE_WEIGHTS.DATA_NATURE_COMPATIBLE_WEAK; // e.g. stringified JSON to string
  }
  if (outNature === 'TEXT_CONTENT_STRING' && inNature === 'GENERIC_STRING') {
    return SCORE_WEIGHTS.DATA_NATURE_COMPATIBLE_STRONG;
  }
  if (outNature === 'FILE_PATH' && inNature === 'GENERIC_STRING') {
    // Path is a string
    return SCORE_WEIGHTS.DATA_NATURE_COMPATIBLE_WEAK;
  }
  if (outNature === 'GENERIC_STRING' && inNature === 'FILE_PATH' && compatibilityQuality > 0.3) {
    // String could be a path
    return SCORE_WEIGHTS.DATA_NATURE_COMPATIBLE_WEAK / 2; // Less confident
  }

  // Mismatches
  if (
    (outNature === 'FILE_PATH' && (inNature === 'DATA_OBJECT' || inNature === 'DATA_ARRAY')) ||
    ((outNature === 'DATA_OBJECT' || outNature === 'DATA_ARRAY') && inNature === 'FILE_PATH') ||
    (outNature === 'NUMERIC' && (inNature === 'DATA_OBJECT' || inNature === 'DATA_ARRAY')) ||
    ((outNature === 'DATA_OBJECT' || outNature === 'DATA_ARRAY') && inNature === 'NUMERIC')
  ) {
    return SCORE_WEIGHTS.DATA_NATURE_MISMATCH_PENALTY;
  }

  return 0; // Default for unhandled different natures
}

const COMMON_STOP_WORDS = new Set([
  'a',
  'an',
  'the',
  'is',
  'are',
  'was',
  'were',
  'of',
  'for',
  'to',
  'in',
  'on',
  'with',
  'and',
  'or',
  'but',
  'if',
  'then',
  'com',
  'www',
  'http',
  'https',
  'plugin',
  'node',
  'handle',
  'port',
  'input',
  'output',
]);

/**
 * Calculates a score based on shared keywords in port descriptions.
 */
function calculateDescriptionKeywordScore(outPort: IOType, inPort: IOType): number {
  const getDescTokens = (port: IOType): Set<string> => {
    let combinedDesc = (port.description || '').toLowerCase();
    const schemaDesc =
      typeof port.jsonSchema?.description === 'string'
        ? port.jsonSchema.description.toLowerCase()
        : undefined;
    const schemaTitle =
      typeof port.jsonSchema?.title === 'string' ? port.jsonSchema.title.toLowerCase() : undefined;
    if (schemaDesc) combinedDesc += ' ' + schemaDesc;
    if (schemaTitle) combinedDesc += ' ' + schemaTitle;
    return new Set(
      combinedDesc
        .split(/[\s\W]+/)
        .filter(token => token.length > 2 && !COMMON_STOP_WORDS.has(token))
    );
  };

  const outTokens = getDescTokens(outPort);
  const inTokens = getDescTokens(inPort);

  if (outTokens.size === 0 || inTokens.size === 0) return 0;

  let sharedCount = 0;
  outTokens.forEach(token => {
    if (inTokens.has(token)) sharedCount++;
  });

  return Math.min(
    SCORE_WEIGHTS.DESCRIPTION_MAX_SCORE,
    sharedCount * SCORE_WEIGHTS.DESCRIPTION_KEYWORD_SHARED
  );
}

/**
 * Checks if a port is likely a "primary" port of the plugin.
 */
function isPrimaryPort(port: IOType, allPorts: IOType[]): boolean {
  const nameLower = port.name.toLowerCase();
  if (
    PRIMARY_PORT_NAME_PATTERNS.some(pattern => nameLower === pattern || nameLower.includes(pattern))
  )
    return true;

  // If it's the first port of type 'object' or 'array', it's often primary
  const firstComplexPort = allPorts.find(p => p.type === 'object' || p.type === 'array');
  if (firstComplexPort && firstComplexPort.name === port.name) return true;

  // If only one port exists, it's primary by default
  if (allPorts.length === 1) return true;

  return false;
}

/**
 * Finds the best matching handles between two nodes based on a scoring system.
 * This replaces the old simpler findBestHandleMatch.
 */
function findBestHandleMatch_NEW( // Renamed temporarily to avoid conflict during dev
  sourceNode: Node<Plugin>,
  targetNode: Node<Plugin>
): {
  sourceHandle: string | null;
  targetHandle: string | null;
  confidence: number;
} {
  let bestMatch = {
    sourceHandle: null as string | null,
    targetHandle: null as string | null,
    score: -Infinity, // Use -Infinity to ensure any positive score is better
  };

  const sourceOutputs = sourceNode.data.outputTypes || [];
  const targetInputs = targetNode.data.inputTypes || [];

  if (sourceOutputs.length === 0 || targetInputs.length === 0) {
    return { ...bestMatch, confidence: 0 };
  }

  const sourceOutputsWithNature: PortInfoWithNature[] = sourceOutputs.map(outPort => ({
    ...outPort,
    nature: determineDataNature(outPort),
  }));
  const targetInputsWithNature: PortInfoWithNature[] = targetInputs.map(inPort => ({
    ...inPort,
    nature: determineDataNature(inPort),
  }));

  for (const outPort of sourceOutputsWithNature) {
    for (const inPort of targetInputsWithNature) {
      let currentScore = 0;

      const compatibilityQuality = getTypeCompatibilityQuality(outPort, inPort);
      if (compatibilityQuality <= 0) {
        continue;
      }
      currentScore += compatibilityQuality * SCORE_WEIGHTS.TYPE_COMPATIBILITY_FACTOR;
      currentScore += calculateNameSimilarityScore(outPort.name, inPort.name);
      currentScore += calculateDataNatureMatchScore(
        outPort.nature,
        inPort.nature,
        compatibilityQuality
      );
      currentScore += calculateDescriptionKeywordScore(outPort, inPort);

      if (
        isPrimaryPort(outPort, sourceOutputsWithNature) &&
        isPrimaryPort(inPort, targetInputsWithNature)
      ) {
        currentScore += SCORE_WEIGHTS.PRIMARY_PORT_HEURISTIC_BOOST;
      }

      if (currentScore > bestMatch.score) {
        bestMatch = {
          sourceHandle: `output-${outPort.name}`,
          targetHandle: `input-${inPort.name}`,
          score: currentScore,
        };
      }
    }
  }

  if (bestMatch.score < SCORE_WEIGHTS.MINIMUM_CONFIDENCE_SCORE && bestMatch.score !== -Infinity) {
    console.warn(
      `[findBestHandleMatch] No confident match found between "${
        sourceNode.id
      }" and "${targetNode.id}". Highest score: ${bestMatch.score.toFixed(2)} (below threshold of ${
        SCORE_WEIGHTS.MINIMUM_CONFIDENCE_SCORE
      }). No automatic edge will be created.`
    );
    return { sourceHandle: null, targetHandle: null, confidence: 0 };
  }

  if (bestMatch.score === -Infinity) {
    // No compatible pairs found at all
    console.warn(
      `[findBestHandleMatch] No compatible handles found between "${sourceNode.id}" and "${targetNode.id}".`
    );
    return { sourceHandle: null, targetHandle: null, confidence: 0 };
  }

  // Normalize score roughly to 0-1 for confidence. Max possible score is around 150-200.
  // This is a very rough normalization. A more principled approach would be better.
  const MAX_EXPECTED_SCORE = 150; // Estimate based on weights
  const confidence = Math.max(0, Math.min(1, bestMatch.score / MAX_EXPECTED_SCORE));

  console.log(
    `[findBestHandleMatch] Best match for "${sourceNode.id}" -> "${
      targetNode.id
    }": ${bestMatch.sourceHandle} -> ${
      bestMatch.targetHandle
    } (Score: ${bestMatch.score.toFixed(2)}, Confidence: ${confidence.toFixed(2)})`
  );
  return {
    sourceHandle: bestMatch.sourceHandle,
    targetHandle: bestMatch.targetHandle,
    confidence,
  };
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
    const pluginDefinition = availablePlugins.find(p => p.name === step.plugin);
    if (!pluginDefinition) {
      console.warn(
        `[WorkflowImport] Plugin definition not found for step: "${step.name}" (plugin: "${step.plugin}"). Skipping node.`
      );
      continue;
    }

    const newNode: Node<Plugin> = {
      id: step.name,
      type: 'plugin',
      position: { x: 0, y: 0 },
      data: { ...pluginDefinition },
    };
    nodes.push(newNode);
    nodeMap.set(newNode.id, newNode);
  }

  // Create Edges based on depends_on, connections, and handle matching
  for (const step of parsedYaml.steps) {
    const targetNode = nodeMap.get(step.name);
    if (!targetNode) continue;

    // Process explicit connections if they exist
    const connections = (step as any).connections?.inputs;
    if (connections) {
      // Handle explicit connections in YAML
      for (const [targetInputName, sourceValue] of Object.entries(connections)) {
        const sourceValueStr = String(sourceValue);
        if (sourceValueStr.startsWith('${') && sourceValueStr.endsWith('}')) {
          // Extract sourceName and outputName from ${sourceName.outputName}
          const connectionPath = sourceValueStr.substring(2, sourceValueStr.length - 1);
          const [sourceNodeName, sourceOutputName] = connectionPath.split('.');
          
          const sourceNode = nodeMap.get(sourceNodeName);
          if (!sourceNode) {
            console.warn(
              `[WorkflowImport] Connection source step "${sourceNodeName}" not found for step "${step.name}". Skipping connection.`
            );
            continue;
          }

          const finalSourceHandle = `output-${sourceOutputName}`;
          const finalTargetHandle = `input-${targetInputName}`;
          const edgeId = `${sourceNode.id}-${finalSourceHandle}-${targetNode.id}-${finalTargetHandle}`;
          
          const newEdge: Edge = {
            id: edgeId,
            source: sourceNode.id,
            target: targetNode.id,
            sourceHandle: finalSourceHandle,
            targetHandle: finalTargetHandle,
            type: 'smoothstep',
            animated: true,
            label: sourceOutputName,
          };
          edges.push(newEdge);
        }
      }
    }

    // Process depends_on relationships (for backwards compatibility)
    for (const fullDependency of step.depends_on) {
      let dependencyName = fullDependency;
      let specifiedOutputHandleName: string | null = null;

      if (fullDependency.includes('.')) {
        const parts = fullDependency.split('.');
        dependencyName = parts[0];
        specifiedOutputHandleName = parts[1];
      }

      const sourceNode = nodeMap.get(dependencyName);
      if (!sourceNode) {
        console.warn(
          `[WorkflowImport] Dependency source step "${dependencyName}" not found for step "${step.name}". Skipping edge.`
        );
        continue;
      }

      let finalSourceHandle: string | null = null;
      let finalTargetHandle: string | null = null;
      let edgeLabel: string | undefined = undefined;

      if (specifiedOutputHandleName) {
        finalSourceHandle = `output-${specifiedOutputHandleName}`;
        edgeLabel = specifiedOutputHandleName;
        // For specified output, find best matching input on target
        // (or the specific one if target is display_message)
        if (
          targetNode.data.name === 'display_message' &&
          targetNode.data.inputTypes.find(inp => inp.name === 'message')
        ) {
          finalTargetHandle = 'input-message';
        } else if (targetNode.data.inputTypes && targetNode.data.inputTypes.length > 0) {
          // Try to find an input that matches the specified output handle name if possible
          const matchingInputByName = targetNode.data.inputTypes.find(
            inp => inp.name === specifiedOutputHandleName
          );
          if (
            matchingInputByName &&
            getTypeCompatibilityQuality(
              {
                ...sourceNode.data.outputTypes.find(op => op.name === specifiedOutputHandleName)!,
                nature: determineDataNature(
                  sourceNode.data.outputTypes.find(op => op.name === specifiedOutputHandleName)!
                ),
              },
              {
                ...matchingInputByName,
                nature: determineDataNature(matchingInputByName),
              }
            ) > 0
          ) {
            finalTargetHandle = `input-${matchingInputByName.name}`;
          } else {
            // Fallback: connect to the first compatible input
            let foundFallbackInput = false;
            for (const ti of targetNode.data.inputTypes) {
              const sourcePort = sourceNode.data.outputTypes.find(
                op => op.name === specifiedOutputHandleName
              );
              if (
                sourcePort &&
                getTypeCompatibilityQuality(
                  { ...sourcePort, nature: determineDataNature(sourcePort) },
                  { ...ti, nature: determineDataNature(ti) }
                ) > 0
              ) {
                finalTargetHandle = `input-${ti.name}`;
                foundFallbackInput = true;
                console.warn(
                  `[WorkflowImport] Connecting specified output "${finalSourceHandle}" from "${sourceNode.id}" to the first compatible input ("${finalTargetHandle}") of "${targetNode.id}". Review if this is intended.`
                );
                break;
              }
            }
            if (!foundFallbackInput) {
              finalTargetHandle = `input-${targetNode.data.inputTypes[0].name}`; // Last resort, first input
              console.warn(
                `[WorkflowImport] Connecting specified output "${finalSourceHandle}" from "${sourceNode.id}" to the very first input ("${finalTargetHandle}") of "${targetNode.id}" as no compatible one was found. Review connection.`
              );
            }
          }
        } else {
          console.warn(
            `[WorkflowImport] Target node "${targetNode.id}" has no input types to connect to from "${sourceNode.id}.${specifiedOutputHandleName}".`
          );
        }
      } else {
        // Use the new intelligent matching if no specific output handle is given
        const matchResult = findBestHandleMatch_NEW(sourceNode, targetNode);
        finalSourceHandle = matchResult.sourceHandle;
        finalTargetHandle = matchResult.targetHandle;
        // Confidence could be used here later if needed: const confidence = matchResult.confidence;
        if (finalSourceHandle) {
          edgeLabel = finalSourceHandle.replace('output-', '');
        }
      }

      if (finalSourceHandle && finalTargetHandle) {
        const edgeId = `${sourceNode.id}-${finalSourceHandle}-${targetNode.id}-${finalTargetHandle}`;
        const newEdge: Edge = {
          id: edgeId,
          source: sourceNode.id,
          target: targetNode.id,
          sourceHandle: finalSourceHandle,
          targetHandle: finalTargetHandle,
          type: 'smoothstep',
          animated: true,
          label: edgeLabel,
        };
        edges.push(newEdge);
      } else {
        console.warn(
          `[WorkflowImport] Failed to create edge between "${dependencyName}" (output: ${
            specifiedOutputHandleName || 'auto'
          }) and "${step.name}" due to handle mismatch or missing handles.`
        );
      }
    }
  }

  return { nodes, edges };
}

/**
 * Converts React Flow nodes and edges back into a YAML string.
 */
export function convertReactFlowToYaml(nodes: Node<Plugin>[], edges: Edge[]): string {
  const workflowMetadata = useWorkflowStore.getState();

  const targetHandles = new Set(edges.map(e => e.targetHandle));
  const sourceNodes = nodes.filter(node => !edges.some(edge => edge.target === node.id));
  const params: WorkflowParam[] = [];
  const addedParamNames = new Set<string>();

  sourceNodes.forEach(node => {
    (node.data.inputTypes || []).forEach(input => {
      const inputHandleId = `input-${input.name}`;
      if (!targetHandles.has(inputHandleId) && !addedParamNames.has(input.name)) {
        params.push({
          name: input.name,
          required: true,
          description: input.description || `Input for ${node.data.name}`,
          type: input.type,
        });
        addedParamNames.add(input.name);
      }
    });
  });

  const steps: WorkflowStep[] = nodes.map(node => {
    const dependencies = edges
      .filter(edge => edge.target === node.id)
      .map(edge => {
        const sourceHandleName = edge.sourceHandle?.replace('output-', '');
        const sourcePlugin = nodes.find(n => n.id === edge.source)?.data;
        let isSpecificHandle = false;
        if (
          sourcePlugin &&
          sourceHandleName && // Ensure sourceHandleName is not undefined
          sourcePlugin.outputTypes.length > 0 // Ensure there are output types to check against
        ) {
          // A handle is specific if it's not the *only* output, OR if its name suggests it's specific
          // (like 'true', 'false', or if the plugin has multiple outputs and this isn't the primary one)
          isSpecificHandle =
            sourcePlugin.outputTypes.some(ot => ot.name === sourceHandleName) &&
            (sourcePlugin.outputTypes.length > 1 ||
              !isPrimaryPort(
                sourcePlugin.outputTypes.find(ot => ot.name === sourceHandleName)!,
                sourcePlugin.outputTypes
              ));

          // Simpler check: if the handle name is literally "true" or "false", or if there are multiple outputs, consider it specific.
          // This was the previous logic, the above is a bit more robust. Let's use a slightly refined one.
          const specificKeywords = ['true', 'false']; // Add other specific, non-data output names if any
          if (specificKeywords.includes(sourceHandleName.toLowerCase())) {
            isSpecificHandle = true;
          } else if (sourcePlugin.outputTypes.length > 1) {
            // If there's more than one output, and this isn't a clearly primary/generic one, it might be specific.
            // This part is tricky. The `isPrimaryPort` might be inverted here.
            // For now, if a named handle is used and there are multiple outputs, assume it's for specific routing.
            const port = sourcePlugin.outputTypes.find(ot => ot.name === sourceHandleName);
            if (port && !isPrimaryPort(port, sourcePlugin.outputTypes)) {
              // if it's NOT the primary, it's specific
              isSpecificHandle = true;
            } else if (
              port &&
              sourcePlugin.outputTypes.length > 1 &&
              isPrimaryPort(port, sourcePlugin.outputTypes) &&
              edge.label !== port.name
            ) {
              // If it IS primary, but the edge label (which comes from specifiedOutputHandleName) implies a choice
              isSpecificHandle = true;
            } else if (port && sourcePlugin.outputTypes.length > 1) {
              // Default to specific if multiple outputs and name matches
              isSpecificHandle = sourcePlugin.outputTypes.some(ot => ot.name === sourceHandleName);
            }
          }
        }

        // Fallback to the previous robust logic from user message if above is too complex or buggy.
        // Previous robust logic (from user message):
        if (sourcePlugin && sourceHandleName) {
          isSpecificHandle =
            sourcePlugin.outputTypes.some(ot => ot.name === sourceHandleName) &&
            sourcePlugin.outputTypes.length > 1;
          // If there's more than one output, and a handle name exists that matches one of them, it's specific.
          // This is simpler and likely what's intended for `depends_on: step.true`
          if (
            ['true', 'false'].includes(sourceHandleName.toLowerCase()) &&
            sourcePlugin.outputTypes.some(ot => ot.name === sourceHandleName)
          ) {
            isSpecificHandle = true;
          }
        }

        if (isSpecificHandle && sourceHandleName) {
          // Ensure sourceHandleName is defined
          return `${edge.source}.${sourceHandleName}`;
        }
        return edge.source;
      })
      .filter((value, index, self) => self.indexOf(value) === index);

    return {
      name: node.id,
      plugin: node.data.name,
      depends_on: dependencies,
      fail_on_error: true,
    };
  });

  const yamlObject: Omit<ParsedWorkflowYaml, 'steps'> & {
    steps: WorkflowStep[];
    params?: WorkflowParam[];
  } = {
    id: workflowMetadata.workflowId ?? `generated-${Date.now()}`,
    name: workflowMetadata.workflowName ?? 'Exported Workflow',
    description: workflowMetadata.workflowDescription ?? 'Workflow exported from workbench',
    params: params.length > 0 ? params : undefined,
    steps: steps,
  };

  try {
    let yamlString = yaml.dump(yamlObject, {
      indent: 2,
      noRefs: true,
      sortKeys: (a, b) => {
        const order = ['id', 'name', 'description', 'params', 'steps'];
        return order.indexOf(a) - order.indexOf(b);
      },
    });

    if (yamlObject.params) {
      yamlString = yamlString.replace(/^params:/m, '\\nparams:');
    }
    yamlString = yamlString.replace(/^steps:/m, '\\nsteps:');
    yamlString = yamlString.replace(/(\\n {2}- name:.*)(\\n {2}- name:)/g, '$1\\n$2');

    return yamlString;
  } catch (e) {
    console.error('Error generating YAML:', e);
    return '# Error generating YAML';
  }
}
