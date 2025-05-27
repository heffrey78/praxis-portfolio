import { create } from 'zustand';
import { Edge, NodeChange, EdgeChange, applyNodeChanges, applyEdgeChanges, Node } from 'reactflow';
import { Plugin, ConfigField, PluginNodeData as PipelinePluginNodeData } from '../types';
import { Agent, AgentConfig, AgentNodeData, HistoryStorageType } from '../types/agent';
import * as yaml from 'js-yaml';

// Define a type for node configuration values
type NodeConfigurations = Record<string, Record<string, unknown>>;

// Define the structure for workflow metadata and the setWorkflow payload
interface WorkflowMetadata {
  id: string | null;
  name: string | null;
  description: string | null;
}

interface SetWorkflowPayload extends WorkflowMetadata {
  nodes: Node<PipelinePluginNodeData>[];
  edges: Edge[];
}

// Corrected WorkflowState interface
interface WorkflowState {
  nodes: Node<PipelinePluginNodeData>[];
  edges: Edge[];
  selectedNodeId: string | null;
  configNodeId: string | null;
  nodeConfigurations: NodeConfigurations;
  workflowId: string | null;
  workflowName: string | null;
  workflowDescription: string | null;
  addNode: (plugin: Plugin, position: { x: number; y: number }) => string;
  updateNodePosition: (nodeId: string, position: { x: number; y: number }) => void;
  addConnection: (connection: Edge) => void;
  removeNode: (nodeId: string) => void;
  setSelectedNodeId: (nodeId: string | null) => void;
  setConfigNodeId: (nodeId: string | null) => void;
  updateNodeConfiguration: (nodeId: string, configuration: Record<string, unknown>) => void;
  getNodeConfiguration: (nodeId: string) => Record<string, unknown>;
  onNodesChange: (changes: NodeChange[]) => void;
  onEdgesChange: (changes: EdgeChange[]) => void;
  setWorkflow: (payload: SetWorkflowPayload) => void;
  clearWorkflow: () => void;
  isSmartBuilderActive: boolean;
  toggleSmartBuilder: () => void;
  setEdges: (edges: Edge[]) => void;

  // Agent mode state
  agentMode: boolean;
  agentConfig: AgentConfig | null;
  agentNodes: Node<AgentNodeData>[];
  agentEdges: Edge[];
  selectedAgentId: string | null;
  agentOverrides: Record<string, Agent>; // Store overridden agent configurations

  // Agent actions
  setAgentMode: (mode: boolean) => void;
  addAgent: (agentData: Agent, position: { x: number; y: number }) => string;
  updateAgent: (agentId: string, agentData: Partial<Agent>) => void;
  removeAgent: (agentId: string) => void;
  connectAgents: (sourceId: string, targetId: string, label?: string) => void;
  importAgentConfig: (config: AgentConfig) => void;
  exportAgentConfig: () => string;
  setAgentOverride: (agentId: string, overriddenAgent: Agent) => void;
  clearAgentOverride: (agentId: string) => void;
  isAgentOverridden: (agentId: string) => boolean;
  getEffectiveAgent: (agentId: string) => Agent | null;
  validateAndCleanEdges: () => void;
}

// Helper functions for localStorage persistence
const WORKFLOW_STORAGE_KEY = 'workbench_workflow_state';
const AGENT_CONFIG_STORAGE_KEY = 'workbench_agent_config_state';

const saveWorkflowToLocalStorage = (state: WorkflowState) => {
  const persistedWorkflowState = {
    nodes: state.nodes,
    edges: state.edges,
    nodeConfigurations: state.nodeConfigurations,
    workflowId: state.workflowId,
    workflowName: state.workflowName,
    workflowDescription: state.workflowDescription,
  };
  try {
    localStorage.setItem(WORKFLOW_STORAGE_KEY, JSON.stringify(persistedWorkflowState));
    console.log('[WorkflowStore] Pipeline Workflow State saved to localStorage');
  } catch (error) {
    console.error('[WorkflowStore] Error saving Pipeline Workflow to localStorage:', error);
  }
};

const saveAgentConfigToLocalStorage = (state: WorkflowState) => {
  const persistedAgentConfigState = {
    agentMode: state.agentMode,
    agentConfig: state.agentConfig,
    agentNodes: state.agentNodes,
    agentEdges: state.agentEdges,
    selectedAgentId: state.selectedAgentId,
    agentOverrides: state.agentOverrides,
  };
  try {
    localStorage.setItem(AGENT_CONFIG_STORAGE_KEY, JSON.stringify(persistedAgentConfigState));
    console.log('[WorkflowStore] Agent Config State saved to localStorage:', {
      agentOverridesCount: Object.keys(state.agentOverrides).length,
      overrideIds: Object.keys(state.agentOverrides),
      agentNodesCount: state.agentNodes.length,
    });
  } catch (error) {
    console.error('[WorkflowStore] Error saving Agent Config to localStorage:', error);
  }
};

const loadWorkflowFromLocalStorage = (): Partial<WorkflowState> => {
  try {
    const savedState = localStorage.getItem(WORKFLOW_STORAGE_KEY);
    if (savedState) {
      const parsedState = JSON.parse(savedState);
      console.log('[WorkflowStore] Pipeline Workflow State loaded from localStorage');
      return parsedState;
    }
  } catch (error) {
    console.error('[WorkflowStore] Error loading Pipeline Workflow from localStorage:', error);
  }
  return {};
};

const loadAgentConfigFromLocalStorage = (): Partial<WorkflowState> => {
  try {
    const savedState = localStorage.getItem(AGENT_CONFIG_STORAGE_KEY);
    if (savedState) {
      const parsedState = JSON.parse(savedState);
      console.log('[WorkflowStore] Agent Config State loaded from localStorage:', {
        agentOverridesCount: parsedState.agentOverrides
          ? Object.keys(parsedState.agentOverrides).length
          : 0,
        overrideIds: parsedState.agentOverrides ? Object.keys(parsedState.agentOverrides) : [],
        agentNodesCount: parsedState.agentNodes ? parsedState.agentNodes.length : 0,
      });
      return parsedState;
    }
  } catch (error) {
    console.error('[WorkflowStore] Error loading Agent Config from localStorage:', error);
  }
  return {};
};

// Initialize state from localStorage if available
const persistedWorkflowState = loadWorkflowFromLocalStorage();
const persistedAgentConfigState = loadAgentConfigFromLocalStorage();

// Helper function to validate edges against available nodes and their handles
const validateEdges = (edges: Edge[], nodes: Node<PipelinePluginNodeData>[]): Edge[] => {
  const nodeMap = new Map(nodes.map(node => [node.id, node]));

  return edges.filter(edge => {
    const sourceNode = nodeMap.get(edge.source);
    const targetNode = nodeMap.get(edge.target);

    // Check if both nodes exist
    if (!sourceNode || !targetNode) {
      console.warn(
        `[WorkflowStore] Removing edge ${edge.id}: Missing node (source: ${edge.source}, target: ${edge.target})`
      );
      return false;
    }

    // Check source handle if specified
    if (edge.sourceHandle) {
      const expectedSourceHandleName = edge.sourceHandle.replace('output-', '');
      const hasSourceHandle = sourceNode.data.outputTypes?.some(
        output => output.name === expectedSourceHandleName
      );
      if (!hasSourceHandle) {
        console.warn(
          `[WorkflowStore] Removing edge ${edge.id}: Source handle "${edge.sourceHandle}" not found on node "${edge.source}"`
        );
        return false;
      }
    }

    // Check target handle if specified
    if (edge.targetHandle) {
      const expectedTargetHandleName = edge.targetHandle.replace('input-', '');
      const hasTargetHandle = targetNode.data.inputTypes?.some(
        input => input.name === expectedTargetHandleName
      );
      if (!hasTargetHandle) {
        console.warn(
          `[WorkflowStore] Removing edge ${edge.id}: Target handle "${edge.targetHandle}" not found on node "${edge.target}". Available inputs: ${targetNode.data.inputTypes?.map(i => i.name).join(', ')}`
        );
        return false;
      }
    }

    return true;
  });
};

// Ensure loaded edges have unique IDs and are valid
const initialPipelineEdges = (() => {
  const edgesWithUniqueIds = (persistedWorkflowState.edges || []).map((edge, index) => {
    return {
      ...edge,
      id: edge.id.match(/.*-\d{13}$/) ? edge.id : `${edge.id}-${Date.now()}-${index}`,
    };
  });

  // Validate edges against nodes (if nodes are available)
  const nodes = persistedWorkflowState.nodes || [];
  if (nodes.length > 0) {
    return validateEdges(edgesWithUniqueIds, nodes);
  }

  return edgesWithUniqueIds;
})();

const initialAgentEdges = (persistedAgentConfigState.agentEdges || []).map((edge, index) => ({
  ...edge,
  id: edge.id.match(/.*-\d{13}$/) ? edge.id : `agent-${edge.id}-${Date.now()}-${index}`,
}));

export const useWorkflowStore = create<WorkflowState>((set, get) => ({
  nodes: persistedWorkflowState.nodes || [],
  edges: initialPipelineEdges,
  selectedNodeId: null,
  configNodeId: null,
  nodeConfigurations: persistedWorkflowState.nodeConfigurations || {},
  workflowId: persistedWorkflowState.workflowId || null,
  workflowName: persistedWorkflowState.workflowName || null,
  workflowDescription: persistedWorkflowState.workflowDescription || null,
  isSmartBuilderActive: false,

  // Agent mode state initialization
  agentMode: persistedAgentConfigState.agentMode || false,
  agentNodes: persistedAgentConfigState.agentNodes || [],
  agentEdges: initialAgentEdges,
  agentConfig: persistedAgentConfigState.agentConfig || null,
  selectedAgentId: persistedAgentConfigState.selectedAgentId || null,
  agentOverrides: persistedAgentConfigState.agentOverrides || {},

  setEdges: newEdges => {
    set(state => {
      if (state.agentMode) {
        const newState = { ...state, agentEdges: newEdges };
        saveAgentConfigToLocalStorage(newState);
        return { agentEdges: newEdges };
      } else {
        const newState = { ...state, edges: newEdges };
        saveWorkflowToLocalStorage(newState);
        return { edges: newEdges };
      }
    });
    console.log('[WorkflowStore] Edges forcibly updated for current mode.');
  },

  setSelectedNodeId: nodeId =>
    set(state => {
      // If we're in pipeline mode and deselecting an agent node, clear agent context
      if (!state.agentMode && !nodeId && state.selectedNodeId) {
        const previousNode = state.nodes.find(n => n.id === state.selectedNodeId);
        if (previousNode?.type === 'agent') {
          // Clear agent context since we're deselecting an agent
          const newState = {
            selectedNodeId: nodeId,
            agentNodes: [],
            agentEdges: [],
            agentConfig: null,
          };
          saveAgentConfigToLocalStorage({ ...state, ...newState });
          return newState;
        }
      }

      if (state.agentMode) {
        return { selectedAgentId: nodeId };
      }
      return { selectedNodeId: nodeId };
    }),

  setConfigNodeId: nodeId => set({ configNodeId: nodeId }),

  updateNodeConfiguration: (nodeId, configuration) => {
    set(state => {
      if (state.agentMode) {
        const agentNodeToUpdate = state.agentNodes.find(n => n.id === nodeId);
        if (agentNodeToUpdate) {
          const updatedAgent = {
            ...agentNodeToUpdate.data.agent,
            ...(configuration as Partial<Agent>),
          };
          const updatedAgentData = {
            ...agentNodeToUpdate.data,
            agent: updatedAgent,
            badges: extractBadges(updatedAgent),
          };
          const updatedReactFlowNode = { ...agentNodeToUpdate, data: updatedAgentData };

          const updatedAgentNodes = state.agentNodes.map(n =>
            n.id === nodeId ? updatedReactFlowNode : n
          );

          let newAgentConfig = state.agentConfig;
          if (newAgentConfig) {
            const agentIndex = newAgentConfig.agents.findIndex(a => a.id === nodeId);
            if (agentIndex > -1) {
              const updatedAgents = [...newAgentConfig.agents];
              updatedAgents[agentIndex] = updatedAgent;
              newAgentConfig = { ...newAgentConfig, agents: updatedAgents };
            }
          }
          const newState = { ...state, agentNodes: updatedAgentNodes, agentConfig: newAgentConfig };
          saveAgentConfigToLocalStorage(newState);
          return newState;
        }
        return state;
      } else {
        // Pipeline mode
        const newState = {
          nodeConfigurations: {
            ...state.nodeConfigurations,
            [nodeId]: configuration,
          },
        };
        saveWorkflowToLocalStorage({ ...state, ...newState });
        return newState;
      }
    });
  },

  getNodeConfiguration: nodeId => {
    const state = get();
    if (state.agentMode) {
      const agentNode = state.agentNodes.find(an => an.id === nodeId);
      if (agentNode && agentNode.data && agentNode.data.agent) {
        // Return a structured configuration, not the whole agent object directly if it doesn't match Record<string, unknown>
        // For now, we assume agent properties are what we want to configure.
        // If Agent type itself is not Record<string, unknown>, this needs careful handling.
        // A simple approach is to return specific configurable parts or the whole object if it's compatible.
        // Casting to unknown first can bypass stricter checks if we are sure about the structure.
        return { ...agentNode.data.agent } as Record<string, unknown>;
      }
      return {};
    }
    return state.nodeConfigurations[nodeId] || {};
  },

  addNode: (plugin, position) => {
    const newNodeId = `${plugin.type}-${plugin.name}-${Date.now()}`;
    const newNode: Node<PipelinePluginNodeData> = {
      id: newNodeId,
      type: 'plugin',
      position,
      data: plugin,
    };
    set(state => {
      const newState = { ...state, nodes: [...state.nodes, newNode] };
      saveWorkflowToLocalStorage(newState);
      return newState;
    });
    return newNodeId;
  },

  updateNodePosition: (nodeId, position) => {
    set(state => {
      if (state.agentMode) {
        const updatedAgentNodes = state.agentNodes.map(node =>
          node.id === nodeId ? { ...node, position } : node
        );
        const newState = { ...state, agentNodes: updatedAgentNodes };
        saveAgentConfigToLocalStorage(newState);
        return newState;
      } else {
        const updatedPipelineNodes = state.nodes.map(node =>
          node.id === nodeId ? { ...node, position } : node
        );
        const newState = { ...state, nodes: updatedPipelineNodes };
        saveWorkflowToLocalStorage(newState);
        return newState;
      }
    });
  },

  addConnection: connection => {
    set(state => {
      if (state.agentMode) {
        const connectionExists = state.agentEdges.some(
          edge =>
            edge.source === connection.source &&
            edge.target === connection.target &&
            edge.sourceHandle === connection.sourceHandle &&
            edge.targetHandle === connection.targetHandle
        );
        if (connectionExists) {
          console.warn('Agent connection already exists');
          return state;
        }
        const newState = { ...state, agentEdges: [...state.agentEdges, connection] };
        saveAgentConfigToLocalStorage(newState);
        return newState;
      } else {
        const connectionExists = state.edges.some(
          edge =>
            edge.source === connection.source &&
            edge.target === connection.target &&
            edge.sourceHandle === connection.sourceHandle &&
            edge.targetHandle === connection.targetHandle
        );
        if (connectionExists) {
          console.warn('Pipeline connection already exists');
          return state;
        }
        const newState = { ...state, edges: [...state.edges, connection] };
        saveWorkflowToLocalStorage(newState);
        return newState;
      }
    });
  },

  removeNode: nodeId => {
    set(state => {
      if (state.agentMode) {
        const newAgentNodes = state.agentNodes.filter(node => node.id !== nodeId);
        const newAgentEdges = state.agentEdges.filter(
          edge => edge.source !== nodeId && edge.target !== nodeId
        );
        const newSelectedAgentId = state.selectedAgentId === nodeId ? null : state.selectedAgentId;
        let newAgentConfig = state.agentConfig;
        if (newAgentConfig) {
          const remainingAgents = newAgentConfig.agents.filter(a => a.id !== nodeId);
          newAgentConfig = {
            ...newAgentConfig,
            agents: remainingAgents,
          };

          // Update default_agent_name if the removed agent was the default
          const removedAgent = state.agentConfig?.agents.find(a => a.id === nodeId);
          if (removedAgent && newAgentConfig.default_agent_name === removedAgent.name) {
            if (remainingAgents.length > 0) {
              newAgentConfig.default_agent_name = remainingAgents[0].name;
            }
          }
        }
        const newState = {
          ...state,
          agentNodes: newAgentNodes,
          agentEdges: newAgentEdges,
          selectedAgentId: newSelectedAgentId,
          agentConfig: newAgentConfig,
        };
        saveAgentConfigToLocalStorage(newState);
        return newState;
      } else {
        const newNodes = state.nodes.filter(
          node => node.id !== nodeId
        ) as Node<PipelinePluginNodeData>[];
        const newEdges = state.edges.filter(
          edge => edge.source !== nodeId && edge.target !== nodeId
        );
        const newSelectedNodeId = state.selectedNodeId === nodeId ? null : state.selectedNodeId;
        const newNodeConfigurations = { ...state.nodeConfigurations };
        delete newNodeConfigurations[nodeId];
        const newState = {
          ...state,
          nodes: newNodes,
          edges: newEdges,
          selectedNodeId: newSelectedNodeId,
          nodeConfigurations: newNodeConfigurations,
        };
        saveWorkflowToLocalStorage(newState);
        return newState;
      }
    });
  },

  onNodesChange: (changes: NodeChange[]) => {
    set(state => {
      if (state.agentMode) {
        const newAgentNodes = applyNodeChanges(changes, state.agentNodes) as Node<AgentNodeData>[];
        let newSelectedAgentId = state.selectedAgentId;
        changes.forEach(change => {
          if (change.type === 'select') {
            if (change.selected) {
              newSelectedAgentId = change.id;
            } else if (newSelectedAgentId === change.id) {
              newSelectedAgentId = null;
            }
          }
        });
        const newState = {
          ...state,
          agentNodes: newAgentNodes,
          selectedAgentId: newSelectedAgentId,
        };
        saveAgentConfigToLocalStorage(newState);
        return newState;
      } else {
        const newPipelineNodes = applyNodeChanges(
          changes,
          state.nodes
        ) as Node<PipelinePluginNodeData>[];
        let newSelectedNodeId = state.selectedNodeId;
        changes.forEach(change => {
          if (change.type === 'select') {
            if (change.selected) {
              newSelectedNodeId = change.id;
            } else if (newSelectedNodeId === change.id) {
              newSelectedNodeId = null;
            }
          }
        });
        const newState = { ...state, nodes: newPipelineNodes, selectedNodeId: newSelectedNodeId };
        saveWorkflowToLocalStorage(newState);
        return newState;
      }
    });
  },

  onEdgesChange: (changes: EdgeChange[]) => {
    set(state => {
      if (state.agentMode) {
        const newAgentEdges = applyEdgeChanges(changes, state.agentEdges);
        const newState = { ...state, agentEdges: newAgentEdges };
        saveAgentConfigToLocalStorage(newState);
        return newState;
      } else {
        const newPipelineEdges = applyEdgeChanges(changes, state.edges);
        const newState = { ...state, edges: newPipelineEdges };
        saveWorkflowToLocalStorage(newState);
        return newState;
      }
    });
  },

  setWorkflow: payload => {
    console.log('[WorkflowStore] Setting new pipeline workflow:', payload);
    const newState = {
      nodes: payload.nodes,
      edges: payload.edges,
      workflowId: payload.id,
      workflowName: payload.name,
      workflowDescription: payload.description,
      selectedNodeId: null,
      configNodeId: null,
      nodeConfigurations: {},
    };
    set(state => ({ ...state, ...newState, agentMode: false }));
    saveWorkflowToLocalStorage({ ...get(), ...newState });
  },

  clearWorkflow: () => {
    const newState = {
      nodes: [],
      edges: [],
      workflowId: null,
      workflowName: null,
      workflowDescription: null,
      selectedNodeId: null,
      configNodeId: null,
      nodeConfigurations: {},
      agentNodes: [],
      agentEdges: [],
      agentConfig: null,
      selectedAgentId: null,
      agentOverrides: {},
    };
    set(state => ({ ...state, ...newState }));
    saveWorkflowToLocalStorage({ ...get(), ...newState });
    saveAgentConfigToLocalStorage({ ...get(), ...newState });
    localStorage.removeItem(WORKFLOW_STORAGE_KEY);
    localStorage.removeItem(AGENT_CONFIG_STORAGE_KEY);
    console.log('[WorkflowStore] Workflow and Agent Config cleared.');
  },

  toggleSmartBuilder: () => {
    set(state => ({
      isSmartBuilderActive: !state.isSmartBuilderActive,
    }));
    console.log(`[WorkflowStore] Smart Builder toggled: ${!get().isSmartBuilderActive}`);
  },

  setAgentMode: mode => {
    console.log('[WorkflowStore.setAgentMode] Called with mode:', mode);

    set(state => {
      console.log('[WorkflowStore.setAgentMode] Current state before switch:', {
        currentMode: state.agentMode,
        agentNodesCount: state.agentNodes.length,
        agentOverridesCount: Object.keys(state.agentOverrides).length,
        overrideIds: Object.keys(state.agentOverrides),
      });

      const newSelectedNodeId = mode ? null : state.selectedNodeId;
      const newSelectedAgentId = !mode ? null : state.selectedAgentId;

      // Don't clear agent context - preserve it when switching modes
      const newState = {
        ...state,
        agentMode: mode,
        selectedNodeId: newSelectedNodeId,
        selectedAgentId: newSelectedAgentId,
        configNodeId: null,
      };

      console.log('[WorkflowStore.setAgentMode] New state after switch:', {
        newMode: newState.agentMode,
        agentNodesCount: newState.agentNodes.length,
        agentOverridesCount: Object.keys(state.agentOverrides).length,
        overrideIds: Object.keys(state.agentOverrides),
      });

      saveAgentConfigToLocalStorage(newState);
      return newState;
    });
    console.log(`[WorkflowStore] Agent mode set to: ${mode}`);
  },

  addAgent: (agentData, position) => {
    const newAgentId = `agent-${agentData.name.replace(/\s+/g, '-').toLowerCase()}-${Date.now()}`;
    // Ensure the new agent has an ID matching the node ID
    const fullAgentData = { ...agentData, id: newAgentId };

    const newAgentNode: Node<AgentNodeData> = {
      id: newAgentId,
      type: 'agent',
      position,
      data: {
        id: newAgentId,
        agent: fullAgentData,
        badges: extractBadges(fullAgentData),
        state: 'idle',
      },
    };
    set(state => {
      const updatedAgentNodes = [...state.agentNodes, newAgentNode];
      const updatedAgentConfigAgents = state.agentConfig
        ? [...state.agentConfig.agents, fullAgentData]
        : [fullAgentData];

      const newAgentConfig = state.agentConfig
        ? {
            ...state.agentConfig,
            agents: updatedAgentConfigAgents,
            // If this is the first agent being added to an existing config, make it the default
            default_agent_name:
              state.agentConfig.agents.length === 0
                ? fullAgentData.name
                : state.agentConfig.default_agent_name,
          }
        : ({
            default_agent_name: fullAgentData.name,
            history_storage: 'sqlite' as HistoryStorageType, // Ensure type correctness
            mcp_servers: {
              praxis_server: {
                type: 'sse',
                url: 'http://127.0.0.1:8081/mcp',
                cache_tools_list: true,
              },
            },
            agents: updatedAgentConfigAgents,
          } as AgentConfig);

      const newState = { ...state, agentNodes: updatedAgentNodes, agentConfig: newAgentConfig };
      saveAgentConfigToLocalStorage(newState);
      return newState;
    });
    return newAgentId;
  },

  updateAgent: (agentId, updates) => {
    set(state => {
      let updatedAgentConfig = state.agentConfig;
      let updatedAgentForNode: Agent | undefined;
      if (updatedAgentConfig) {
        const agentIndex = updatedAgentConfig.agents.findIndex(a => a.id === agentId);
        if (agentIndex > -1) {
          const currentAgent = updatedAgentConfig.agents[agentIndex];
          updatedAgentForNode = { ...currentAgent, ...updates };
          const updatedAgents = [...updatedAgentConfig.agents];
          updatedAgents[agentIndex] = updatedAgentForNode;
          updatedAgentConfig = { ...updatedAgentConfig, agents: updatedAgents };
        }
      }

      const updatedAgentNodes = state.agentNodes.map(node =>
        node.id === agentId && updatedAgentForNode
          ? {
              ...node,
              data: {
                ...node.data,
                agent: updatedAgentForNode,
                badges: extractBadges(updatedAgentForNode),
              },
            }
          : node
      );

      const newState = { ...state, agentNodes: updatedAgentNodes, agentConfig: updatedAgentConfig };
      saveAgentConfigToLocalStorage(newState);
      return newState;
    });
  },

  removeAgent: agentId => {
    get().removeNode(agentId);
  },

  connectAgents: (sourceId, targetId, label) => {
    const newEdge: Edge = {
      id: `agentEdge-${sourceId}-${targetId}-${Date.now()}`,
      source: sourceId,
      target: targetId,
      type: 'smoothstep',
      animated: true,
      label: label || '',
    };
    get().addConnection(newEdge);
  },

  importAgentConfig: (config: AgentConfig) => {
    const newAgentNodes: Node<AgentNodeData>[] = [];
    const newAgentEdges: Edge[] = [];
    const processedConnections = new Set<string>();

    // Get current overrides to preserve them
    const currentOverrides = get().agentOverrides;
    console.log('[WorkflowStore.importAgentConfig] Existing overrides:', {
      count: Object.keys(currentOverrides).length,
      ids: Object.keys(currentOverrides),
    });

    // First, create all agent nodes
    config.agents.forEach((agent: Agent, index: number) => {
      const agentNodeId = agent.id || `imported-agent-${index}-${Date.now()}`;
      // Ensure agent has an ID, consistent with how new agents are added
      const agentWithId = { ...agent, id: agentNodeId };

      // Apply override if it exists
      const effectiveAgent = currentOverrides[agentNodeId] || agentWithId;
      console.log(`[WorkflowStore.importAgentConfig] Agent ${agentNodeId}:`, {
        hasOverride: !!currentOverrides[agentNodeId],
        originalTools: agentWithId.availableTools.length,
        effectiveTools: effectiveAgent.availableTools.length,
      });

      newAgentNodes.push({
        id: agentNodeId,
        type: 'agent',
        position: { x: Math.random() * 400, y: Math.random() * 400 },
        data: {
          id: agentNodeId,
          agent: effectiveAgent,
          badges: extractBadges(effectiveAgent),
          state: 'idle',
        },
      });
    });

    // Then, create edges with bidirectional detection
    config.agents.forEach((agent: Agent) => {
      const sourceAgentId = agent.id;
      agent.handoffNames.forEach((handoffName: string) => {
        const targetAgent = config.agents.find((a: Agent) => a.name === handoffName);
        if (targetAgent && targetAgent.id && sourceAgentId) {
          // Create a unique key for this connection (sorted to handle bidirectional)
          const connectionKey = [sourceAgentId, targetAgent.id].sort().join('-');

          // Check if we've already processed this connection
          if (!processedConnections.has(connectionKey)) {
            processedConnections.add(connectionKey);

            // Check if this is a bidirectional connection
            const isBidirectional = targetAgent.handoffNames.includes(agent.name);

            newAgentEdges.push({
              id: `agentEdge-${sourceAgentId}-to-${targetAgent.id}-${Date.now()}`,
              source: sourceAgentId,
              target: targetAgent.id,
              label: isBidirectional ? '⟷' : agent.description,
              type: 'smoothstep',
              animated: true,
              style: isBidirectional
                ? {
                    stroke: '#FF9800',
                    strokeWidth: 3,
                  }
                : undefined,
              markerEnd: {
                type: 'arrowclosed',
                color: '#FF9800',
              } as any,
              markerStart: isBidirectional
                ? ({
                    type: 'arrowclosed',
                    color: '#FF9800',
                  } as any)
                : undefined,
            });
          }
        }
      });
    });

    set(state => {
      const updatedAgents = newAgentNodes.map(n => n.data.agent);
      let updatedConfig = { ...config, agents: updatedAgents };

      // Ensure default_agent_name is valid
      if (updatedAgents.length === 1) {
        updatedConfig.default_agent_name = updatedAgents[0].name;
      } else if (updatedAgents.length > 1) {
        const defaultAgentExists = updatedAgents.some(
          agent => agent.name === updatedConfig.default_agent_name
        );
        if (!defaultAgentExists) {
          updatedConfig.default_agent_name = updatedAgents[0].name;
        }
      }

      const newState = {
        ...state,
        agentConfig: updatedConfig,
        agentNodes: newAgentNodes,
        agentEdges: newAgentEdges,
        agentMode: true,
      };
      saveAgentConfigToLocalStorage(newState);
      return newState;
    });
  },

  exportAgentConfig: () => {
    const state = get();
    if (!state.agentConfig) return '';

    // Create a copy of the agent config with overridden agents
    const exportConfig = { ...state.agentConfig };
    exportConfig.agents = exportConfig.agents.map(agent => {
      // If this agent has an override, use the overridden version
      const override = state.agentOverrides[agent.id];
      return override || agent;
    });

    // Ensure default_agent_name is set correctly
    if (exportConfig.agents.length === 1) {
      // If there's only one agent, it should be the default
      exportConfig.default_agent_name = exportConfig.agents[0].name;
    } else if (exportConfig.agents.length > 1) {
      // If there are multiple agents, ensure the default agent exists in the list
      const defaultAgentExists = exportConfig.agents.some(
        agent => agent.name === exportConfig.default_agent_name
      );
      if (!defaultAgentExists) {
        // If the current default doesn't exist, use the first agent as default
        exportConfig.default_agent_name = exportConfig.agents[0].name;
      }
    }

    return agentConfigToYaml(exportConfig);
  },

  setAgentOverride: (agentId, overriddenAgent) => {
    console.log('[WorkflowStore.setAgentOverride] Called with:', {
      agentId,
      overriddenAgent: {
        id: overriddenAgent.id,
        name: overriddenAgent.name,
        tools: overriddenAgent.availableTools,
      },
    });

    set(state => {
      const newAgentOverrides = { ...state.agentOverrides, [agentId]: overriddenAgent };

      // Also update the agent node data to reflect the override
      const updatedAgentNodes = state.agentNodes.map(node =>
        node.id === agentId
          ? {
              ...node,
              data: {
                ...node.data,
                agent: overriddenAgent,
                badges: extractBadges(overriddenAgent),
              },
            }
          : node
      );

      const newState = {
        ...state,
        agentOverrides: newAgentOverrides,
        agentNodes: updatedAgentNodes,
      };

      console.log('[WorkflowStore.setAgentOverride] New state:', {
        overridesCount: Object.keys(newAgentOverrides).length,
        overrideIds: Object.keys(newAgentOverrides),
        updatedNodeFound: updatedAgentNodes.some(n => n.id === agentId),
      });

      saveAgentConfigToLocalStorage(newState);
      return newState;
    });
  },

  clearAgentOverride: agentId => {
    set(state => {
      const newAgentOverrides = { ...state.agentOverrides };
      delete newAgentOverrides[agentId];

      // Restore the original agent data from agentConfig
      let originalAgent: Agent | undefined;
      if (state.agentConfig) {
        originalAgent = state.agentConfig.agents.find(a => a.id === agentId);
      }

      const updatedAgentNodes = state.agentNodes.map(node =>
        node.id === agentId && originalAgent
          ? {
              ...node,
              data: {
                ...node.data,
                agent: originalAgent,
                badges: extractBadges(originalAgent),
              },
            }
          : node
      );

      const newState = {
        ...state,
        agentOverrides: newAgentOverrides,
        agentNodes: updatedAgentNodes,
      };
      saveAgentConfigToLocalStorage(newState);
      return newState;
    });
  },

  isAgentOverridden: agentId => {
    const state = get();
    return !!state.agentOverrides[agentId];
  },

  getEffectiveAgent: agentId => {
    const state = get();
    // Return override if it exists, otherwise return the base agent from agentConfig
    const override = state.agentOverrides[agentId];
    if (override) {
      return override;
    }

    // Return the base agent from agentConfig
    if (state.agentConfig) {
      return state.agentConfig.agents.find(a => a.id === agentId) || null;
    }

    return null;
  },

  validateAndCleanEdges: () => {
    set(state => {
      if (state.agentMode) {
        // For agent mode, basic validation (agents don't have complex handle structures)
        const validAgentEdges = state.agentEdges.filter(edge => {
          const sourceExists = state.agentNodes.some(node => node.id === edge.source);
          const targetExists = state.agentNodes.some(node => node.id === edge.target);
          if (!sourceExists || !targetExists) {
            console.warn(`[WorkflowStore] Removing invalid agent edge: ${edge.id}`);
            return false;
          }
          return true;
        });

        const newState = { ...state, agentEdges: validAgentEdges };
        saveAgentConfigToLocalStorage(newState);
        return { agentEdges: validAgentEdges };
      } else {
        // For pipeline mode, validate against plugin handles
        const validPipelineEdges = validateEdges(state.edges, state.nodes);
        const newState = { ...state, edges: validPipelineEdges };
        saveWorkflowToLocalStorage(newState);
        return { edges: validPipelineEdges };
      }
    });
    console.log('[WorkflowStore] Edge validation completed');
  },
}));

// Import extractBadges utility function (assuming it will be created in agentUtils.ts)
import { extractBadges } from '../utils/agentUtils';
import { agentConfigToYaml } from '../utils/agentYamlParser';

console.log('[WorkflowStore] Initialized with persisted pipeline state:', persistedWorkflowState);
console.log(
  '[WorkflowStore] Initialized with persisted agent config state:',
  persistedAgentConfigState
);
