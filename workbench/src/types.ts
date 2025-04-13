export interface PluginIO {
  name: string;
  description: string;
  type: string;
  jsonSchema: string | null;
}

export type NodeType =
  | "source"
  | "transform"
  | "interaction"
  | "flow-loop"
  | "flow-conditional"
  | "composite";

export interface ConfigField {
  name: string;
  description: string;
  type: string;
  required: boolean;
  options?: string[];
  default?: unknown;
}

export interface Plugin {
  type: NodeType;
  name: string;
  description: string;
  inputTypes: PluginIO[];
  outputTypes: PluginIO[];
  configFields: Record<string, unknown>[] | ConfigField[];
  category?: string; // For additional grouping
}

export interface PluginData {
  plugins: Plugin[];
}

export interface NodeStyle {
  shape:
    | "rectangle"
    | "pill"
    | "capsule"
    | "diamond"
    | "hexagon"
    | "tabbed-rectangle";
  color: string;
  icon: string;
  resizable: boolean;
}

export interface WorkflowNode extends Plugin {
  id: string;
  position: { x: number; y: number };
  style?: NodeStyle;
}

export interface WorkflowConnection {
  id: string;
  source: string;
  sourceHandle: string;
  target: string;
  targetHandle: string;
  label?: string;
  type?: string;
  style?: {
    stroke?: string;
    strokeWidth?: number;
    animated?: boolean;
  };
}

export enum ConnectionStatus {
  Valid = "valid",
  Invalid = "invalid",
  Dragging = "dragging",
}

export const NODE_COLORS = {
  source: "#2196F3", // Cool Blue
  transform: "#9C27B0", // Purple
  interaction: "#FF9800", // Orange
  "flow-loop": "#4CAF50", // Green
  "flow-conditional": "#F44336", // Red
  composite: "#78909C", // Grey
};

export const NODE_ICONS = {
  source: "📂",
  transform: "🔄",
  interaction: "💬",
  "flow-loop": "🔁",
  "flow-conditional": "❓",
  composite: "📋",
};
