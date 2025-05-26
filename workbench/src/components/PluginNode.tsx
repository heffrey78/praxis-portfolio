import React, { memo, useCallback } from 'react';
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

  const handleConfigClick = useCallback(
    (event: React.MouseEvent) => {
      event.stopPropagation();
      setConfigNodeId(id);
    },
    [id, setConfigNodeId]
  );

  const nodeColor = NODE_COLORS[data.type] || '#78909C';
  const nodeIcon = NODE_ICONS[data.type] || '📦';

  // Calculate handle positions for multiple inputs/outputs
  const inputHandleStyles = data.inputTypes.map((_, index) => {
    const total = data.inputTypes.length;
    const position = ((index + 1) / (total + 1)) * 100;
    return { top: `${position}%` };
  });

  const outputHandleStyles = data.outputTypes.map((_, index) => {
    const total = data.outputTypes.length;
    const position = ((index + 1) / (total + 1)) * 100;
    return { top: `${position}%` };
  });

  return (
    <div
      className={`
        px-4 py-2 shadow-md bg-white border-2 border-gray-200 rounded-md
        ${selected ? 'border-gray-400' : ''}
      `}
      style={{
        borderColor: selected ? nodeColor : '#e5e7eb',
        borderWidth: selected ? 2 : 1,
        minWidth: '200px',
      }}
    >
      {/* Header */}
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <span className="text-lg">{nodeIcon}</span>
          <div className="text-sm font-bold">{data.name}</div>
        </div>
        <button
          onClick={handleConfigClick}
          className="w-5 h-5 rounded hover:bg-gray-100 flex items-center justify-center"
        >
          ⚙️
        </button>
      </div>

      {/* Type badge */}
      <div className="text-xs text-gray-500 capitalize">{data.type}</div>

      {/* Input handles */}
      {data.inputTypes.map((input, index) => (
        <Handle
          key={`input-${input.name}`}
          type="target"
          position={Position.Left}
          id={`input-${input.name}`}
          style={inputHandleStyles[index]}
          className="plugin-handle"
          title={input.name}
        />
      ))}

      {/* Output handles */}
      {data.outputTypes.map((output, index) => (
        <Handle
          key={`output-${output.name}`}
          type="source"
          position={Position.Right}
          id={`output-${output.name}`}
          style={outputHandleStyles[index]}
          className="plugin-handle"
          title={output.name}
        />
      ))}

      {/* Labels for handles */}
      {data.inputTypes.length > 0 && (
        <div className="absolute left-0 top-0 h-full pointer-events-none">
          {data.inputTypes.map((input, index) => (
            <div
              key={`label-input-${input.name}`}
              className="absolute text-xs text-gray-600 font-medium"
              style={{
                top: inputHandleStyles[index].top,
                left: '-8px',
                transform: 'translateY(-50%) translateX(-100%)',
                whiteSpace: 'nowrap',
              }}
            >
              {input.name}
            </div>
          ))}
        </div>
      )}

      {data.outputTypes.length > 0 && (
        <div className="absolute right-0 top-0 h-full pointer-events-none">
          {data.outputTypes.map((output, index) => (
            <div
              key={`label-output-${output.name}`}
              className="absolute text-xs text-gray-600 font-medium"
              style={{
                top: outputHandleStyles[index].top,
                right: '-8px',
                transform: 'translateY(-50%) translateX(100%)',
                whiteSpace: 'nowrap',
              }}
            >
              {output.name}
            </div>
          ))}
        </div>
      )}
    </div>
  );
});
