import React, { memo, useCallback, useState } from 'react';
import { Handle, Position } from 'reactflow';
import { useWorkflowStore } from '../store/workflowStore';
import { Plugin, NODE_COLORS, NODE_ICONS, NodeType } from '../types';
import { fetchFullAgentConfiguration } from '../utils/pluginFetcher';
import { HistoryStorageType } from '../types/agent';

interface PluginNodeProps {
  data: Plugin;
  id: string;
  selected?: boolean;
}

export const PluginNode = memo(({ data, id, selected = false }: PluginNodeProps) => {
  const setConfigNodeId = useWorkflowStore(state => state.setConfigNodeId);
  const [isHovered, setIsHovered] = useState(false);

  const handleConfigClick = useCallback(
    (event: React.MouseEvent) => {
      event.stopPropagation();
      setConfigNodeId(id);
    },
    [id, setConfigNodeId]
  );

  const nodeColor = NODE_COLORS[data.type] || '#78909C';
  const nodeIcon = NODE_ICONS[data.type] || '📦';

  // Professional grid-based spacing with dynamic height calculation
  const maxConnections = Math.max(data.inputTypes.length, data.outputTypes.length, 1);
  const baseHeight = 60; // Reduced height since type badge is now external
  const connectionHeight = 32; // Increased from 28px to 32px for better label spacing
  const minSpacing = 36; // Minimum spacing between connections

  // Calculate dynamic height based on actual spacing needs
  const calculateNodeHeight = () => {
    if (maxConnections === 1) {
      return baseHeight + connectionHeight;
    }
    // For multiple connections, ensure minimum spacing
    const requiredSpacing = minSpacing * maxConnections;
    const calculatedHeight =
      baseHeight + Math.max(connectionHeight * maxConnections, requiredSpacing);
    return calculatedHeight;
  };

  const nodeHeight = calculateNodeHeight();

  // Grid-based handle positioning - no flex, pure mathematical positioning
  const getHandlePosition = (index: number, total: number) => {
    if (total === 1) {
      return { top: '50%', transform: 'translateY(-50%)' };
    }
    // Start after header (40px) and distribute evenly with more spacing
    const availableSpace = nodeHeight - 40;
    const step = availableSpace / (total + 1);
    const minSpacing = 36; // Minimum 36px between handles
    const actualStep = Math.max(step, minSpacing);
    return { top: `${40 + actualStep * (index + 1)}px` };
  };

  // Separate label positioning that doesn't inherit handle transforms
  const getLabelPosition = (index: number, total: number) => {
    if (total === 1) {
      // For single items, position at 50% but don't use transform on the label
      return { top: '50%' };
    }
    // Start after header (40px) and distribute evenly with more spacing
    const availableSpace = nodeHeight - 40;
    const step = availableSpace / (total + 1);
    const minSpacing = 36; // Minimum 36px between labels for readability
    const actualStep = Math.max(step, minSpacing);
    return { top: `${40 + actualStep * (index + 1)}px` };
  };

  const inputHandleStyles = data.inputTypes.map((_, index) =>
    getHandlePosition(index, data.inputTypes.length)
  );

  const outputHandleStyles = data.outputTypes.map((_, index) =>
    getHandlePosition(index, data.outputTypes.length)
  );

  const inputLabelStyles = data.inputTypes.map((_, index) =>
    getLabelPosition(index, data.inputTypes.length)
  );

  const outputLabelStyles = data.outputTypes.map((_, index) =>
    getLabelPosition(index, data.outputTypes.length)
  );

  return (
    <div className="relative">
      {/* Type Badge - Centered on top border */}
      <div
        className="absolute z-10 px-2 py-1 text-xs font-medium border rounded-md shadow-sm bg-white"
        style={{
          top: '-10px', // Moved up 2 more pixels from -8px
          left: '50%',
          transform: 'translateX(-50%)', // Center horizontally
          borderColor: `${nodeColor}40`,
          color: nodeColor,
        }}
      >
        {data.type}
      </div>

      <div
        className="relative bg-white border-2 rounded-lg group"
        style={{
          borderColor: selected ? nodeColor : 'var(--color-border)',
          minWidth: '200px',
          height: `${nodeHeight}px`,
          boxShadow: selected
            ? `0 0 0 2px ${nodeColor}20, var(--shadow-lg)`
            : isHovered
              ? 'var(--shadow-md)'
              : 'var(--shadow-sm)',
          // REMOVE ALL TRANSITIONS FOR ZERO DRAG LATENCY
        }}
        onMouseEnter={() => setIsHovered(true)}
        onMouseLeave={() => setIsHovered(false)}
      >
        {/* Configuration Button - Top Right Corner, further from content */}
        <button
          onClick={handleConfigClick}
          className="absolute z-20 flex items-center justify-center bg-white border-2 rounded-full shadow-md hover:shadow-lg hover:scale-105"
          style={{
            borderColor: nodeColor,
            color: nodeColor,
            width: '32px',
            height: '32px',
            top: '-16px',
            right: '-16px',
            // REMOVE ALL TRANSITIONS FOR ZERO DRAG LATENCY
          }}
          title="Configure node"
        >
          <svg
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z" />
            <circle cx="12" cy="12" r="3" />
          </svg>
        </button>

        {/* Header Section - More prominent title */}
        <div className="p-4 pb-2">
          <div className="flex items-center gap-3">
            <span className="flex-shrink-0 text-xl" style={{ color: nodeColor }}>
              {nodeIcon}
            </span>
            <div className="flex-1 min-w-0">
              <h3
                className="text-lg font-bold leading-tight truncate"
                style={{ color: 'var(--color-text-primary)' }}
                title={data.name}
              >
                {data.name}
              </h3>
            </div>
          </div>
        </div>

        {/* Input Handles */}
        {data.inputTypes.map((input, index) => (
          <Handle
            key={`input-${input.name}`}
            type="target"
            position={Position.Left}
            id={`input-${input.name}`}
            style={{
              ...inputHandleStyles[index],
              left: '-6px', // Move handle outward to bisect the border
            }}
            className="plugin-handle"
            title={input.name}
          />
        ))}

        {/* Output Handles */}
        {data.outputTypes.map((output, index) => (
          <Handle
            key={`output-${output.name}`}
            type="source"
            position={Position.Right}
            id={`output-${output.name}`}
            style={{
              ...outputHandleStyles[index],
              right: '-6px', // Move handle outward to bisect the border
            }}
            className="plugin-handle"
            title={output.name}
          />
        ))}

        {/* Input Labels - Always visible, grid-positioned */}
        {data.inputTypes.length > 0 && (
          <div className="absolute top-0 left-0 h-full pointer-events-none">
            {data.inputTypes.map((input, index) => (
              <div
                key={`label-input-${input.name}`}
                className="absolute px-2 py-1 text-xs font-medium bg-white border rounded-md shadow-sm"
                style={{
                  top: inputLabelStyles[index].top,
                  left: '-16px',
                  transform: 'translateY(-50%) translateX(-100%)',
                  whiteSpace: 'nowrap',
                  zIndex: 1000, // Highest z-index to ensure labels are always on top
                  borderColor: 'var(--color-border)',
                  color: 'var(--color-text-secondary)',
                  opacity: isHovered || data.inputTypes.length > 1 ? 1 : 0.8,
                  // REMOVE ALL TRANSITIONS FOR ZERO DRAG LATENCY
                }}
              >
                {input.name}
              </div>
            ))}
          </div>
        )}

        {/* Output Labels - Always visible, grid-positioned */}
        {data.outputTypes.length > 0 && (
          <div className="absolute top-0 right-0 h-full pointer-events-none">
            {data.outputTypes.map((output, index) => (
              <div
                key={`label-output-${output.name}`}
                className="absolute px-2 py-1 text-xs font-medium bg-white border rounded-md shadow-sm"
                style={{
                  top: outputLabelStyles[index].top,
                  right: '-16px',
                  transform: 'translateY(-50%) translateX(100%)',
                  whiteSpace: 'nowrap',
                  zIndex: 1000, // Highest z-index to ensure labels are always on top
                  borderColor: 'var(--color-border)',
                  color: 'var(--color-text-secondary)',
                  opacity: isHovered || data.outputTypes.length > 1 ? 1 : 0.8,
                  // REMOVE ALL TRANSITIONS FOR ZERO DRAG LATENCY
                }}
              >
                {output.name}
              </div>
            ))}
          </div>
        )}

        {/* Hover State Enhancement */}
        {isHovered && (
          <div
            className="absolute inset-0 rounded-lg pointer-events-none"
            style={{
              background: `linear-gradient(135deg, ${nodeColor}08, ${nodeColor}04)`,
              // REMOVE ALL TRANSITIONS FOR ZERO DRAG LATENCY
            }}
          />
        )}
      </div>
    </div>
  );
});
