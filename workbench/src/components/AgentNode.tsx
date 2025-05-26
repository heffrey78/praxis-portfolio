import React, { memo, useCallback, useState } from 'react';
import { Handle, Position, NodeProps } from 'reactflow'; // Import NodeProps
import { useWorkflowStore } from '../store/workflowStore';
import { AgentNodeData } from '../types/agent';
import { Plugin } from '../types';
import { extractBadges } from '../utils/agentUtils'; // This will be created later
// import { AgentToolsModal } from './AgentToolsModal';

// Define the props for AgentNode using NodeProps for better type safety with React Flow
export const AgentNode: React.FC<NodeProps<AgentNodeData> & { availablePlugins?: Plugin[] }> = memo(
  ({ data, id, selected = false, availablePlugins = [] }) => {
    const setConfigNodeId = useWorkflowStore(state => state.setConfigNodeId);
    const updateAgent = useWorkflowStore(state => state.updateAgent);
    const isAgentOverridden = useWorkflowStore(state => state.isAgentOverridden);
    const agentConfig = useWorkflowStore(state => state.agentConfig);
    const badges = extractBadges(data.agent); // data.agent should be an Agent object

    const [showToolsModal, setShowToolsModal] = useState(false);

    const isOverridden = isAgentOverridden(id);
    const isEntryPoint = agentConfig?.default_agent_name === data.agent.name;

    const handleConfigClick = useCallback(
      (event: React.MouseEvent) => {
        event.stopPropagation();
        setConfigNodeId(id);
      },
      [id, setConfigNodeId]
    );

    const handleToolsClick = useCallback((event: React.MouseEvent) => {
      event.stopPropagation();
      setShowToolsModal(true);
    }, []);

    const handleDoubleClick = useCallback(
      (event: React.MouseEvent) => {
        event.stopPropagation();
        // We'll handle this at the App level to avoid circular imports
        console.log('Double-clicked agent node:', id);
      },
      [id]
    );

    // Handle drag over for tool drops
    const handleDragOver = useCallback((event: React.DragEvent) => {
      event.preventDefault();
      event.stopPropagation();
      // Check if this is a tool being dragged
      const toolData = event.dataTransfer.types.includes('application/reactflow/tool');
      if (toolData) {
        event.dataTransfer.dropEffect = 'copy';
      }
    }, []);

    // Handle tool drop
    const handleDrop = useCallback(
      (event: React.DragEvent) => {
        event.preventDefault();
        event.stopPropagation();

        const toolDataString = event.dataTransfer.getData('application/reactflow/tool');
        if (toolDataString) {
          try {
            const toolData = JSON.parse(toolDataString);
            const { plugin, targetAgentId } = toolData;

            // Only add if this is the target agent or if no specific target
            if (!targetAgentId || targetAgentId === id) {
              // Add the tool to this agent
              const currentAgent = data.agent;
              if (!currentAgent.availableTools.includes(plugin.name)) {
                const updatedAgent = {
                  ...currentAgent,
                  availableTools: [...currentAgent.availableTools, plugin.name],
                };
                updateAgent(id, updatedAgent);
                console.log(`Added tool "${plugin.name}" to agent "${currentAgent.name}"`);
              }
            }
          } catch (error) {
            console.error('Failed to parse tool drop data:', error);
          }
        }
      },
      [id, data.agent, updateAgent]
    );

    return (
      <div
        className={`
          px-4 py-2 shadow-md bg-white border-2 rounded-md relative
          ${selected ? 'border-orange-600' : 'border-gray-200'}
          ${isEntryPoint ? 'ring-2 ring-green-400' : ''}
          ${isOverridden ? 'ring-2 ring-yellow-400' : ''}
        `}
        style={{
          borderColor: selected ? '#ea580c' : isEntryPoint ? '#22c55e' : '#e5e7eb',
          borderWidth: selected || isEntryPoint ? 2 : 1,
          minWidth: '200px',
          backgroundColor: '#fed7aa',
        }}
        title={`Agent: ${data.agent.name}${isOverridden ? ' (Overridden)' : ''}`}
        onDoubleClick={handleDoubleClick}
        onDragOver={handleDragOver}
        onDrop={handleDrop}
      >
        {/* Status badges - positioned above node */}
        <div className="absolute -top-3 left-1/2 transform -translate-x-1/2 flex gap-1 z-10">
          {isOverridden && (
            <div
              className="bg-gray-100 text-gray-500 rounded px-2 py-0.5 text-xs shadow-sm border border-gray-300"
              title="Agent configuration has been overridden"
            >
              overridden
            </div>
          )}
          {badges.tools && (
            <div
              className="bg-gray-700 text-white rounded-full w-5 h-5 flex items-center justify-center text-xs shadow-md border border-orange-400"
              title={`Tools: ${data.agent.availableTools?.length || 0}`}
              onClick={handleToolsClick}
            >
              🔧
            </div>
          )}
          {badges.mcp && (
            <div
              className="bg-gray-700 text-white rounded-full w-5 h-5 flex items-center justify-center text-xs shadow-md border border-orange-400"
              title={`MCP Servers: ${data.agent.mcpServers?.length || 0}`}
            >
              ☁️
            </div>
          )}
          {badges.guardrails && (
            <div
              className="bg-gray-700 text-white rounded-full w-5 h-5 flex items-center justify-center text-xs shadow-md border border-orange-400"
              title={`Guardrails: ${data.agent.guardrails?.length || 0}`}
            >
              🛡️
            </div>
          )}
        </div>

        {/* Main content */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="text-2xl">{data.agent.name.includes('🤖') ? '' : '🤖'}</span>
            <div className="flex flex-col">
              <span className="text-gray-800 font-semibold text-sm">{data.agent.name}</span>
              {isEntryPoint && (
                <span className="text-xs text-green-600 font-bold">ENTRY POINT</span>
              )}
            </div>
          </div>
          <button
            onClick={handleConfigClick}
            className="w-5 h-5 rounded hover:bg-orange-200 flex items-center justify-center"
            aria-label="Configure agent"
            title="Configure agent"
          >
            ⚙️
          </button>
        </div>

        {/* Handles */}
        <Handle type="target" position={Position.Left} className="agent-handle" />
        <Handle type="source" position={Position.Right} className="agent-handle" />

        {/* Agent Tools Modal */}
        {/* {showToolsModal && (
          <AgentToolsModal
            isOpen={showToolsModal}
            onClose={() => setShowToolsModal(false)}
            agentNodeId={id}
            availablePlugins={availablePlugins}
          />
        )} */}
      </div>
    );
  }
);

// Ensure a default export if this is the main export of the file,
// or ensure it's correctly imported elsewhere.
// For React Flow, named exports for node types are common.
