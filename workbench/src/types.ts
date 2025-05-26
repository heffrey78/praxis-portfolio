import { Node } from 'reactflow';

export enum NodeType {
  Source = 'source',
  Transform = 'transform',
  Interaction = 'interaction',
  FlowLoop = 'flow-loop',
  FlowConditional = 'flow-conditional',
  Composite = 'composite',
  Pipeline = 'pipeline',
  Agent = 'agent',
}

export const NODE_COLORS: Record<NodeType, string> = {
  [NodeType.Source]: '#3b82f6', // Blue
  [NodeType.Transform]: '#8b5cf6', // Purple
  [NodeType.Interaction]: '#FF9800', // Orange
  [NodeType.FlowLoop]: '#4CAF50', // Green
  [NodeType.FlowConditional]: '#F44336', // Red
  [NodeType.Composite]: '#78909C', // Grey
  [NodeType.Pipeline]: '#06b6d4', // Cyan
  [NodeType.Agent]: '#f59e0b', // Amber/Orange gradient
};

export const NODE_ICONS: Record<NodeType, string> = {
  [NodeType.Source]: '📂',
  [NodeType.Transform]: '🔄',
  [NodeType.Interaction]: '💬',
  [NodeType.FlowLoop]: '🔁',
  [NodeType.FlowConditional]: '❓',
  [NodeType.Composite]: '📋',
  [NodeType.Pipeline]: '🔗',
  [NodeType.Agent]: '🤖',
};

export enum ConnectionStatus {
  Valid = 'valid',
  Invalid = 'invalid',
  Dragging = 'dragging',
}

export interface IOType {
  name: string;
  description: string;
  type: string; // e.g., 'string', 'array', 'object', 'boolean', 'number', 'unknown', 'any'
  jsonSchema: Record<string, unknown> | null;
}

export interface ConfigField {
  name: string;
  description: string;
  type: string;
  required?: boolean;
  default?: unknown;
}

export interface Plugin {
  type: NodeType;
  name: string;
  description: string;
  inputTypes: IOType[];
  outputTypes: IOType[];
  configFields: ConfigField[];
  category: string;
  agentData?: {
    id: string;
    handoffNames: string[];
    defaultModel: string;
    systemPrompt: string;
    availableTools: string[];
    // Add other necessary agent fields
  };
}

export interface PluginData {
  plugins: Plugin[];
}

export interface NodeStyle {
  shape: 'rectangle' | 'pill' | 'capsule' | 'diamond' | 'hexagon' | 'tabbed-rectangle';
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

export type PluginNodeData = Plugin;
export type PluginNode = Node<PluginNodeData>;
