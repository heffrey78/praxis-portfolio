import { create } from 'zustand';
import { Edge, NodeChange, EdgeChange, applyNodeChanges, applyEdgeChanges, Node } from 'reactflow';
import { Plugin } from '../types';

// Define a type for node configuration values
type NodeConfigurations = Record<string, Record<string, unknown>>;

// Define the structure for workflow metadata and the setWorkflow payload
interface WorkflowMetadata {
  id: string | null;
  name: string | null;
  description: string | null;
}

interface SetWorkflowPayload extends WorkflowMetadata {
  nodes: Node<Plugin>[];
  edges: Edge[];
}

// Corrected WorkflowState interface
interface WorkflowState {
  nodes: Node<Plugin>[];
  edges: Edge[];
  selectedNodeId: string | null;
  configNodeId: string | null; // Added to track which node is being configured
  nodeConfigurations: NodeConfigurations; // Store node-specific configurations
  workflowId: string | null; // Defined directly
  workflowName: string | null; // Defined directly
  workflowDescription: string | null; // Defined directly
  addNode: (plugin: Plugin, position: { x: number; y: number }) => void;
  updateNodePosition: (nodeId: string, position: { x: number; y: number }) => void;
  addConnection: (connection: Edge) => void;
  removeNode: (nodeId: string) => void;
  setSelectedNodeId: (nodeId: string | null) => void;
  setConfigNodeId: (nodeId: string | null) => void;
  updateNodeConfiguration: (nodeId: string, configuration: Record<string, unknown>) => void;
  getNodeConfiguration: (nodeId: string) => Record<string, unknown>;
  onNodesChange: (changes: NodeChange[]) => void;
  onEdgesChange: (changes: EdgeChange[]) => void;
  setWorkflow: (payload: SetWorkflowPayload) => void; // Added action
  clearWorkflow: () => void; // Add the clearWorkflow action type
  isSmartBuilderActive: boolean; // Add smart builder state
  toggleSmartBuilder: () => void; // Add smart builder toggle action
  setEdges: (edges: Edge[]) => void; // Action to forcibly set edges
}

// Helper functions for localStorage persistence
const STORAGE_KEY = 'workbench_workflow_state';

const saveToLocalStorage = (state: WorkflowState) => {
  const persistedState = {
    nodes: state.nodes,
    edges: state.edges,
    nodeConfigurations: state.nodeConfigurations,
    workflowId: state.workflowId,
    workflowName: state.workflowName,
    workflowDescription: state.workflowDescription,
  };
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(persistedState));
    console.log('[WorkflowStore] State saved to localStorage');
  } catch (error) {
    console.error('[WorkflowStore] Error saving to localStorage:', error);
  }
};

const loadFromLocalStorage = (): Partial<WorkflowState> => {
  try {
    const savedState = localStorage.getItem(STORAGE_KEY);
    if (savedState) {
      const parsedState = JSON.parse(savedState);
      console.log('[WorkflowStore] State loaded from localStorage');
      return parsedState;
    }
  } catch (error) {
    console.error('[WorkflowStore] Error loading from localStorage:', error);
  }
  return {};
};

// Initialize state from localStorage if available
const persistedState = loadFromLocalStorage();

// Ensure loaded edges have unique IDs
const initialEdges = (persistedState.edges || []).map((edge, index) => ({
  ...edge,
  // If ID doesn't look like it has a timestamp (e.g., ends with a number after a dash),
  // append one. This is a simple check; a more robust check might be needed
  // depending on exact old ID formats.
  id: edge.id.match(/.*-\d{13}$/) ? edge.id : `${edge.id}-${Date.now()}-${index}`,
}));

export const useWorkflowStore = create<WorkflowState>((set, get) => ({
  nodes: persistedState.nodes || [],
  edges: initialEdges, // Use the processed edges with unique IDs
  selectedNodeId: null,
  configNodeId: null,
  nodeConfigurations: persistedState.nodeConfigurations || {},
  workflowId: persistedState.workflowId || null,
  workflowName: persistedState.workflowName || null,
  workflowDescription: persistedState.workflowDescription || null,
  isSmartBuilderActive: false, // Initialize smart builder state

  setEdges: newEdges => {
    // Definition for setEdges
    set(state => {
      const newState = { ...state, edges: newEdges };
      saveToLocalStorage(newState); // Save updated state including new edges
      return { edges: newEdges }; // Only return the changed part for Zustand
    });
    console.log('[WorkflowStore] Edges forcibly updated.');
  },

  setSelectedNodeId: nodeId => set({ selectedNodeId: nodeId }),

  setConfigNodeId: nodeId => set({ configNodeId: nodeId }),

  updateNodeConfiguration: (nodeId, configuration) => {
    set(state => {
      const newState = {
        nodeConfigurations: {
          ...state.nodeConfigurations,
          [nodeId]: configuration,
        },
      };
      saveToLocalStorage({ ...state, ...newState });
      return newState;
    });
    console.log(`[WorkflowStore] Updated configuration for node: ${nodeId}`, configuration);
  },

  getNodeConfiguration: nodeId => {
    return get().nodeConfigurations[nodeId] || {};
  },

  addNode: (plugin, position) => {
    const newNode: Node<Plugin> = {
      id: `${plugin.type}-${plugin.name}-${Date.now()}`,
      type: 'plugin',
      position,
      data: plugin,
    };

    set(state => {
      const newState = {
        nodes: [...state.nodes, newNode],
      };
      saveToLocalStorage({ ...state, ...newState });
      return newState;
    });
  },

  updateNodePosition: (nodeId, position) => {
    set(state => {
      const newState = {
        nodes: state.nodes.map(node => (node.id === nodeId ? { ...node, position } : node)),
      };
      saveToLocalStorage({ ...state, ...newState });
      return newState;
    });
  },

  addConnection: connection => {
    const { edges } = get();
    const connectionExists = edges.some(
      edge =>
        edge.source === connection.source &&
        edge.target === connection.target &&
        edge.sourceHandle === connection.sourceHandle &&
        edge.targetHandle === connection.targetHandle
    );

    if (connectionExists) {
      console.warn('Connection already exists');
      return;
    }

    set(state => {
      const newState = {
        edges: [...state.edges, connection],
      };
      saveToLocalStorage({ ...state, ...newState });
      return newState;
    });
  },

  removeNode: nodeId => {
    set(state => {
      const newState = {
        nodes: state.nodes.filter(node => node.id !== nodeId),
        edges: state.edges.filter(edge => edge.source !== nodeId && edge.target !== nodeId),
        selectedNodeId: state.selectedNodeId === nodeId ? null : state.selectedNodeId,
      };
      saveToLocalStorage({ ...state, ...newState });
      return newState;
    });
  },

  onNodesChange: (changes: NodeChange[]) => {
    // --- DIAGNOSTIC LOGGING ---
    changes.forEach(change => {
      if (change.type === 'remove') {
        console.log('[WorkflowStore] Node Remove Change:', change);
      }
      if (change.type === 'select') {
        console.log('[WorkflowStore] Node Select Change:', change);
      }
    });
    // --- END LOGGING ---

    set(state => {
      const newState = {
        nodes: applyNodeChanges(changes, state.nodes) as Node<Plugin>[],
      };
      saveToLocalStorage({ ...state, ...newState });
      return newState;
    });
    changes.forEach(change => {
      if (change.type === 'select' && change.selected) {
        set({ selectedNodeId: change.id });
      } else if (change.type === 'select' && !change.selected) {
        if (get().selectedNodeId === change.id) {
          set({ selectedNodeId: null });
        }
      }
    });
  },

  onEdgesChange: (changes: EdgeChange[]) => {
    // --- DIAGNOSTIC LOGGING ---
    changes.forEach(change => {
      if (change.type === 'remove') {
        console.log('[WorkflowStore] Edge Remove Change:', change);
      }
    });
    // --- END LOGGING ---

    set(state => {
      const newState = {
        edges: applyEdgeChanges(changes, state.edges),
      };
      saveToLocalStorage({ ...state, ...newState });
      return newState;
    });
  },

  // Action to replace the entire workflow state
  setWorkflow: payload => {
    console.log('[WorkflowStore] Setting new workflow:', payload);
    const newState = {
      nodes: payload.nodes,
      edges: payload.edges,
      workflowId: payload.id,
      workflowName: payload.name,
      workflowDescription: payload.description,
      selectedNodeId: null, // Reset selection
    };
    set(newState);
    saveToLocalStorage({ ...get(), ...newState });
  },

  // Action to clear the entire workflow state
  clearWorkflow: () => {
    const newState = {
      nodes: [],
      edges: [],
      workflowId: null,
      workflowName: null,
      workflowDescription: null,
      selectedNodeId: null, // Reset selection as well
      configNodeId: null, // Reset configuration modal
      nodeConfigurations: {}, // Clear node configurations
    };
    set(newState);
    saveToLocalStorage({ ...get(), ...newState });
    // Also clear localStorage
    localStorage.removeItem(STORAGE_KEY);
    console.log('[WorkflowStore] Workflow cleared.');
  },

  // Action to toggle the smart builder mode
  toggleSmartBuilder: () => {
    set(state => ({
      isSmartBuilderActive: !state.isSmartBuilderActive,
    }));
    console.log(`[WorkflowStore] Smart Builder toggled: ${!get().isSmartBuilderActive}`);
  },
}));
