import React, { memo, useCallback } from 'react';
import { Handle, Position } from 'reactflow';
import { useWorkflowStore } from '../store/workflowStore';
import { Plugin, NODE_COLORS, NODE_ICONS, NodeType } from '../types';

interface PluginNodeProps {
  data: Plugin;
  id: string;
  selected?: boolean;
}

// Get shape styling based on node type
const getNodeShape = (type: NodeType) => {
  switch (type) {
    case 'source':
      return 'rounded-l-full rounded-r-md'; // Left-anchored pill
    case 'transform':
      return 'rounded-md'; // Rounded rectangle
    case 'interaction':
      return 'rounded-full'; // Horizontal capsule (pill)
    case 'flow-conditional':
      // return "diamond-shape"; // Diamond using clip-path
      return 'rounded-md'; // Temporarily using rectangle for flow nodes
    case 'flow-loop':
      // return "clip-path-hexagon"; // Hexagon using clip-path
      return 'rounded-md'; // Temporarily using rectangle for flow nodes
    case 'composite':
      return 'rounded-t-md'; // Rectangle with tabs
    default:
      return 'rounded-md';
  }
};

// Note: This function is defined for future use but not currently used
/* 
const isNodeResizable = (type: NodeType): boolean => {
  switch (type) {
    case "source":
      return false;
    case "transform":
      return true;
    case "interaction":
      return true;
    case "flow-conditional":
      return true;
    case "flow-loop":
      return false;
    case "composite":
      return true;
    default:
      return false;
  }
};
*/

export const PluginNode = memo(({ data, id, selected = false }: PluginNodeProps) => {
  const setConfigNodeId = useWorkflowStore(state => state.setConfigNodeId);

  const handleConfigClick = useCallback((event: React.MouseEvent) => {
    event.stopPropagation(); // Prevent node selection
    setConfigNodeId(id);
  }, [id, setConfigNodeId]);
  // Get node color and icon
  const nodeColor = NODE_COLORS[data.type] || '#78909C';
  const nodeIcon = NODE_ICONS[data.type] || '📦';
  const nodeShape = getNodeShape(data.type);
  const isSourceNode = data.type === 'source';

  // --- WIDTH ADJUSTMENT --- //
  // Using same width for all nodes temporarily
  const minWidth = 464;
  const maxWidth = 520;

  // Base container classes without content rotation
  const containerClasses = `
    flex flex-col shadow-md border
    min-w-[${minWidth}px] max-w-[${maxWidth}px]
    transition-all duration-150
    ${nodeShape}
    ${selected ? 'ring-2 ring-blue-500' : isSourceNode ? 'border-blue-300' : 'border-gray-200'}
    ${isSourceNode ? 'text-white' : 'text-gray-800'}
  `;

  // Apply unified background for source nodes
  const containerStyle = {
    backgroundColor: isSourceNode ? nodeColor : undefined,
    minHeight: 'auto', // Use auto height for all nodes
    // Removed custom width/height for conditional nodes
  };

  // --- ICON POSITIONING & HEADER SPACING --- //
  // Icon positioning for source nodes is handled here via absolute positioning.
  // Adjust padding (`pl-8`) below to change space between icon and title for source nodes.
  const headerClasses = `
    relative /* Needed for absolute icon positioning */
    pl-4 pr-3 py-2
    ${!isSourceNode ? 'border-t-4' : 'border-none'}
    ${selected && !isSourceNode ? 'bg-opacity-70' : !isSourceNode ? 'bg-opacity-50' : ''}
  `;

  const headerStyle = isSourceNode
    ? {} // No special header style if source node
    : {
        backgroundColor: `${nodeColor}30`,
        borderTopColor: nodeColor,
      };

  const connectionSectionClasses = `
    px-4 py-3 flex justify-between
    ${isSourceNode ? '' : 'bg-gray-50 border-t border-gray-200'}
  `;

  return (
    <div className={containerClasses} style={containerStyle}>
      {/* Header */}
      <div className={`${headerClasses} ${isSourceNode ? 'pt-4' : ''}`} style={headerStyle}>
        <div className="flex items-center justify-between w-full">
          <div className={`flex items-center gap-3 ${isSourceNode ? 'pl-2' : ''} pr-10`}>
            <span
              className={`flex items-center justify-center p-1.5 rounded-md ${
                isSourceNode ? 'absolute -left-2 top-0 text-2xl' : 'text-sm'
              }`}
              style={{
                backgroundColor: isSourceNode ? 'rgba(255,255,255,0.2)' : `${nodeColor}20`,
                color: isSourceNode ? 'white' : nodeColor,
                width: '28px',
                height: '28px',
              }}
            >
              {nodeIcon}
            </span>
            <span
              className={`text-xs font-semibold truncate max-w-[140px] ${
                isSourceNode ? 'text-white' : 'text-gray-800'
              }`}
              title={data.name}
            >
              {data.name}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <span
              className={`text-[10px] px-1.5 py-0.5 rounded capitalize ${
                isSourceNode ? 'bg-white bg-opacity-20 text-white' : 'bg-white bg-opacity-50'
              }`}
              style={{ color: isSourceNode ? undefined : nodeColor }}
            >
              {/* Directly map the NodeType to display text */}
              {data.type === NodeType.Source && 'Source'}
              {data.type === NodeType.Transform && 'Transform'}
              {data.type === NodeType.Interaction && 'Interaction'}
              {data.type === NodeType.FlowLoop && 'Loop'}
              {data.type === NodeType.FlowConditional && 'Conditional'}
              {data.type === NodeType.Composite && 'Composite'}
            </span>
            
            {/* Gear icon for configuration */}
            <button
              onClick={handleConfigClick}
              className={`w-6 h-6 flex items-center justify-center rounded-full transition-colors ${isSourceNode ? 'text-white hover:bg-white hover:bg-opacity-20' : 'text-gray-500 hover:bg-gray-100'}`}
              aria-label="Configure plugin"
              title="Configure plugin"
            >
              <svg xmlns="http://www.w3.org/2000/svg" className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      {/* Body - only show if there's a description
        {data.description && (
          <div className={`${bodyClasses} px-2 text-gray-500`}>
            {data.description}
          </div>
        )} */}

      {/* Connection Points Section */}
      <div className={connectionSectionClasses}>
        {/* Input Ports - Source nodes should not have inputs per spec, but handle case if data includes them */}
        <div className="flex flex-col gap-3">
          {data.inputTypes.map((input, idx) => (
            <div key={`input-${idx}`} className="relative flex items-center gap-1 group">
              {/* --- PORT POSITIONING (Input) --- */}
              {/* This div wrapper controls the exact position of the input handle. */}
              {/* 'left: 0' & 'transform: translateX(-50%)' center it on the left edge. */}
              <div
                className="absolute"
                style={{ left: -8, transform: 'translateX(-50%)' }}
                title="Input Port"
              >
                {/* Handle specific styling (color, border) */}
                <Handle
                  type="target"
                  position={Position.Left}
                  id={`input-${input.name}`}
                  className="w-3 h-3 !rounded-full block"
                  style={{
                    backgroundColor: 'white',
                    border: `2px solid #FF9800`,
                  }}
                />
              </div>
              {/* --- LABEL POSITIONING (Input) --- */}
              {/* 'pl-2' adds space between handle area and label. */}
              {/* Vertical alignment is controlled by 'items-center' on the parent div. */}
              <span
                className={`text-[10px] capitalize whitespace-nowrap truncate max-w-[100px] ${
                  isSourceNode ? 'text-blue-100' : 'text-gray-600'
                }`}
                title={input.name}
              >
                {input.name}
              </span>
            </div>
          ))}
        </div>

        {/* Output Ports */}
        <div className="flex flex-col items-end gap-3">
          {data.outputTypes.map((output, idx) => (
            <div
              key={`output-${idx}`}
              className="relative flex items-center justify-end gap-1 group"
            >
              {/* --- LABEL POSITIONING (Output) --- */}
              {/* 'pr-2' adds space between label and handle area. */}
              {/* Vertical alignment is controlled by 'items-center' on the parent div. */}
              <span
                className={`text-[10px] capitalize whitespace-nowrap truncate max-w-[100px] ${
                  isSourceNode ? 'text-blue-100' : 'text-gray-600'
                }`}
                title={output.name}
              >
                {output.name}
              </span>
              {/* --- PORT POSITIONING (Output) --- */}
              {/* This div wrapper controls the exact position of the output handle. */}
              {/* 'right: 0' & 'transform: translateX(50%)' center it on the right edge. */}
              <div
                className="absolute"
                style={{ right: -22, transform: 'translateX(50%)' }}
                title="Output Port"
              >
                {/* Handle specific styling (color, border) */}
                <Handle
                  type="source"
                  position={Position.Right}
                  id={`output-${output.name}`}
                  className="w-3 h-3 !rounded-full block"
                  style={{
                    backgroundColor: isSourceNode ? nodeColor : 'white',
                    border: `2px solid ${isSourceNode ? 'white' : nodeColor}`,
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
});
