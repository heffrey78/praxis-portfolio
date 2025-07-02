import React, { memo, useCallback, useState } from 'react';
import { Handle, Position, NodeProps } from 'reactflow'; // Import NodeProps
import { useWorkflowStore } from '../store/workflowStore';
import { AgentNodeData } from '../types/agent';
import { Plugin } from '../types';
import { extractBadges } from '../utils/agentUtils'; // This will be created later
// import { AgentEditMode } from './AgentEditMode';
// import { AgentToolsModal } from './AgentToolsModal';

// Define the props for AgentNode using NodeProps for better type safety with React Flow
export const AgentNode: React.FC<NodeProps<AgentNodeData> & { availablePlugins?: Plugin[] }> = memo(
  ({ data, id, selected = false, availablePlugins = [] }) => {
    const setConfigNodeId = useWorkflowStore(state => state.setConfigNodeId);
    const updateAgent = useWorkflowStore(state => state.updateAgent);
    const setAgentOverride = useWorkflowStore(state => state.setAgentOverride);
    const isAgentOverridden = useWorkflowStore(state => state.isAgentOverridden);
    const agentConfig = useWorkflowStore(state => state.agentConfig);
    const badges = extractBadges(data.agent); // data.agent should be an Agent object

    const [showToolsModal, setShowToolsModal] = useState(false);
    const [showEditMode, setShowEditMode] = useState(false);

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
        setShowEditMode(true);
      },
      []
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
              console.log('[AgentNode.handleDrop] Current agent before update:', {
                id: currentAgent.id,
                name: currentAgent.name,
                tools: currentAgent.availableTools,
              });

              if (!currentAgent.availableTools.includes(plugin.name)) {
                const updatedAgent = {
                  ...currentAgent,
                  availableTools: [...currentAgent.availableTools, plugin.name],
                };
                console.log('[AgentNode.handleDrop] Updated agent:', {
                  id: updatedAgent.id,
                  name: updatedAgent.name,
                  tools: updatedAgent.availableTools,
                });

                updateAgent(id, updatedAgent);
                // Mark this agent as overridden to persist the changes
                setAgentOverride(id, updatedAgent);
                console.log(
                  `[AgentNode.handleDrop] Added tool "${plugin.name}" to agent "${currentAgent.name}" (ID: ${id})`
                );
              } else {
                console.log(
                  `[AgentNode.handleDrop] Tool "${plugin.name}" already exists on agent "${currentAgent.name}"`
                );
              }
            }
          } catch (error) {
            console.error('Failed to parse tool drop data:', error);
          }
        }
      },
      [id, data.agent, updateAgent, setAgentOverride]
    );

    return (
      <div className="relative">
        <div
          className={`
            relative bg-gradient-to-r from-orange-500 to-orange-600 border-2 rounded-lg group border-orange-800
            ${selected ? 'ring-2 ring-blue-500' : ''}
            ${isOverridden ? 'ring-2 ring-yellow-400' : ''}
          `}
          style={{
            minWidth: '200px',
            height: '80px',
            boxShadow: selected ? '0 0 0 2px #ea580c20, var(--shadow-lg)' : 'var(--shadow-sm)',
          }}
          title={`Agent: ${data.agent.name}${isOverridden ? ' (Overridden)' : ''}`}
          onDoubleClick={handleDoubleClick}
          onDragOver={handleDragOver}
          onDrop={handleDrop}
        >
          {/* Configuration Button - Top Right Corner */}
          <button
            onClick={handleConfigClick}
            className="absolute z-20 flex items-center justify-center bg-white border-2 rounded-full shadow-md hover:shadow-lg hover:scale-105"
            style={{
              borderColor: '#ea580c',
              color: '#ea580c',
              width: '32px',
              height: '32px',
              top: '-16px',
              right: '-16px',
            }}
            title="Configure agent"
            aria-label="Configure agent"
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

          {/* Status badges - positioned above node */}
          <div className="absolute z-10 flex gap-1 transform -translate-x-1/2 -top-3 left-1/2">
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
                className="flex items-center justify-center w-5 h-5 text-xs text-white bg-gray-700 border border-orange-400 rounded-full shadow-md"
                title={`Tools: ${data.agent.availableTools?.length || 0}`}
                onClick={handleToolsClick}
              >
                🔧
              </div>
            )}
            {badges.mcp && (
              <div
                className="flex items-center justify-center w-5 h-5 text-xs text-white bg-gray-700 border border-orange-400 rounded-full shadow-md"
                title={`MCP Servers: ${data.agent.mcpServers?.length || 0}`}
              >
                ☁️
              </div>
            )}
            {badges.guardrails && (
              <div
                className="flex items-center justify-center w-5 h-5 text-xs text-white bg-gray-700 border border-orange-400 rounded-full shadow-md"
                title={`Guardrails: ${data.agent.guardrails?.length || 0}`}
              >
                🛡️
              </div>
            )}
          </div>

          {/* Main content */}
          <div className="p-4 pb-2">
            <div className="flex items-center gap-3">
              <span className="flex-shrink-0 text-xl" style={{ color: '#ea580c' }}>
                🤖
              </span>
              <div className="flex-1 min-w-0">
                <h3
                  className="text-lg font-bold leading-tight truncate"
                  style={{ color: 'var(--color-text-primary)' }}
                  title={data.agent.name}
                >
                  {data.agent.name}
                </h3>
              </div>
            </div>
          </div>

          {/* Handles */}
          <Handle
            type="target"
            position={Position.Left}
            className="agent-handle"
            style={{
              left: '-6px',
              top: '50%',
              transform: 'translateY(-50%)',
            }}
          />
          <Handle
            type="source"
            position={Position.Right}
            className="agent-handle"
            style={{
              right: '-6px',
              top: '50%',
              transform: 'translateY(-50%)',
            }}
          />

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

        {/* Entry Point Badge - Centered on bottom border */}
        {isEntryPoint && (
          <div
            className="absolute z-10 px-2 py-1 text-xs font-bold text-green-600 bg-white border rounded-md shadow-sm whitespace-nowrap"
            style={{
              bottom: '-10px',
              left: '50%',
              transform: 'translateX(-50%)',
              borderColor: '#22c55e40',
            }}
          >
            ENTRY POINT
          </div>
        )}

        {/* Agent Edit Mode Modal */}
        {/* <AgentEditMode
          isOpen={showEditMode}
          onClose={() => setShowEditMode(false)}
        /> */}
      </div>
    );
  }
);

// Ensure a default export if this is the main export of the file,
// or ensure it's correctly imported elsewhere.
// For React Flow, named exports for node types are common.
