import { create } from "zustand";
import {
  Edge,
  NodeChange,
  EdgeChange,
  applyNodeChanges,
  applyEdgeChanges,
  Node,
} from "reactflow";
import { Plugin } from "../types";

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
  workflowId: string | null; // Defined directly
  workflowName: string | null; // Defined directly
  workflowDescription: string | null; // Defined directly
  addNode: (plugin: Plugin, position: { x: number; y: number }) => void;
  updateNodePosition: (
    nodeId: string,
    position: { x: number; y: number }
  ) => void;
  addConnection: (connection: Edge) => void;
  removeNode: (nodeId: string) => void;
  setSelectedNodeId: (nodeId: string | null) => void;
  onNodesChange: (changes: NodeChange[]) => void;
  onEdgesChange: (changes: EdgeChange[]) => void;
  setWorkflow: (payload: SetWorkflowPayload) => void; // Added action
  clearWorkflow: () => void; // Add the clearWorkflow action type
  isSmartBuilderActive: boolean; // Add smart builder state
  toggleSmartBuilder: () => void; // Add smart builder toggle action
}

export const useWorkflowStore = create<WorkflowState>((set, get) => ({
  nodes: [],
  edges: [],
  selectedNodeId: null,
  workflowId: null,
  workflowName: null,
  workflowDescription: null,
  isSmartBuilderActive: false, // Initialize smart builder state

  setSelectedNodeId: (nodeId) => set({ selectedNodeId: nodeId }),

  addNode: (plugin, position) => {
    const newNode: Node<Plugin> = {
      id: `${plugin.type}-${plugin.name}-${Date.now()}`,
      type: "plugin",
      position,
      data: plugin,
    };

    set((state) => ({
      nodes: [...state.nodes, newNode],
    }));
  },

  updateNodePosition: (nodeId, position) => {
    set((state) => ({
      nodes: state.nodes.map((node) =>
        node.id === nodeId ? { ...node, position } : node
      ),
    }));
  },

  addConnection: (connection) => {
    const { edges } = get();
    const connectionExists = edges.some(
      (edge) =>
        edge.source === connection.source &&
        edge.target === connection.target &&
        edge.sourceHandle === connection.sourceHandle &&
        edge.targetHandle === connection.targetHandle
    );

    if (connectionExists) {
      console.warn("Connection already exists");
      return;
    }

    set((state) => ({
      edges: [...state.edges, connection],
    }));
  },

  removeNode: (nodeId) => {
    set((state) => ({
      nodes: state.nodes.filter((node) => node.id !== nodeId),
      edges: state.edges.filter(
        (edge) => edge.source !== nodeId && edge.target !== nodeId
      ),
      selectedNodeId:
        state.selectedNodeId === nodeId ? null : state.selectedNodeId,
    }));
  },

  onNodesChange: (changes: NodeChange[]) => {
    // --- DIAGNOSTIC LOGGING ---
    changes.forEach((change) => {
      if (change.type === "remove") {
        console.log("[WorkflowStore] Node Remove Change:", change);
      }
      if (change.type === "select") {
        console.log("[WorkflowStore] Node Select Change:", change);
      }
    });
    // --- END LOGGING ---

    set((state) => ({
      nodes: applyNodeChanges(changes, state.nodes) as Node<Plugin>[],
    }));
    changes.forEach((change) => {
      if (change.type === "select" && change.selected) {
        set({ selectedNodeId: change.id });
      } else if (change.type === "select" && !change.selected) {
        if (get().selectedNodeId === change.id) {
          set({ selectedNodeId: null });
        }
      }
    });
  },

  onEdgesChange: (changes: EdgeChange[]) => {
    // --- DIAGNOSTIC LOGGING ---
    changes.forEach((change) => {
      if (change.type === "remove") {
        console.log("[WorkflowStore] Edge Remove Change:", change);
      }
    });
    // --- END LOGGING ---

    set((state) => ({
      edges: applyEdgeChanges(changes, state.edges),
    }));
  },

  // Action to replace the entire workflow state
  setWorkflow: (payload) => {
    console.log("[WorkflowStore] Setting new workflow:", payload);
    set({
      nodes: payload.nodes,
      edges: payload.edges,
      workflowId: payload.id,
      workflowName: payload.name,
      workflowDescription: payload.description,
      selectedNodeId: null, // Reset selection
    });
  },

  // Action to clear the entire workflow state
  clearWorkflow: () => {
    set({
      nodes: [],
      edges: [],
      workflowId: null,
      workflowName: null,
      workflowDescription: null,
      selectedNodeId: null, // Reset selection as well
    });
    console.log("[WorkflowStore] Workflow cleared.");
  },

  // Action to toggle the smart builder mode
  toggleSmartBuilder: () => {
    set((state) => ({
      isSmartBuilderActive: !state.isSmartBuilderActive,
    }));
    console.log(
      `[WorkflowStore] Smart Builder toggled: ${!get().isSmartBuilderActive}`
    );
  },
}));
