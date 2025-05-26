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
  [NodeType.Source]: '#3b82f6', // Blue - matches CSS var(--color-source)
  [NodeType.Transform]: '#8b5cf6', // Purple - matches CSS var(--color-transform)
  [NodeType.Interaction]: '#10b981', // Green - matches CSS var(--color-interaction)
  [NodeType.FlowLoop]: '#ef4444', // Red - matches CSS var(--color-loop)
  [NodeType.FlowConditional]: '#f59e0b', // Amber - matches CSS var(--color-conditional)
  [NodeType.Composite]: '#78909C', // Grey - keeping existing
  [NodeType.Pipeline]: '#6366f1', // Indigo - matches CSS var(--color-pipeline)
  [NodeType.Agent]: '#f97316', // Orange - matches CSS var(--color-agent)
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
