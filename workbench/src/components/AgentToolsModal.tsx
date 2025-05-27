import React, { useState, useEffect, useCallback } from 'react';
import { Agent } from '../types/agent';
import { useWorkflowStore } from '../store/workflowStore';
import { Plugin } from '../types';

interface AgentToolsModalProps {
  isOpen: boolean;
  onClose: () => void;
  agentNodeId: string | null;
  availablePlugins: Plugin[];
}

export const AgentToolsModal: React.FC<AgentToolsModalProps> = ({
  isOpen,
  onClose,
  agentNodeId,
  availablePlugins,
}) => {
  const agentNodes = useWorkflowStore(state => state.agentNodes);
  const updateAgent = useWorkflowStore(state => state.updateAgent);
  const setAgentOverride = useWorkflowStore(state => state.setAgentOverride);
  const getEffectiveAgent = useWorkflowStore(state => state.getEffectiveAgent);

  // Get current agent data - use effective agent (with overrides applied)
  const currentAgent = agentNodeId ? getEffectiveAgent(agentNodeId) : null;

  // Add ESC key handler
  useEffect(() => {
    const handleEsc = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && isOpen) {
        onClose();
      }
    };

    if (isOpen) {
      document.addEventListener('keydown', handleEsc);
      return () => {
        document.removeEventListener('keydown', handleEsc);
      };
    }
  }, [isOpen, onClose]);

  const handleAddTool = useCallback(
    (toolName: string) => {
      if (!currentAgent || !agentNodeId) return;

      if (!currentAgent.availableTools.includes(toolName)) {
        const updatedAgent = {
          ...currentAgent,
          availableTools: [...currentAgent.availableTools, toolName],
        };
        updateAgent(agentNodeId, updatedAgent);
        setAgentOverride(agentNodeId, updatedAgent);
      }
    },
    [currentAgent, agentNodeId, updateAgent, setAgentOverride]
  );

  const handleRemoveTool = useCallback(
    (toolNameToRemove: string) => {
      if (!currentAgent || !agentNodeId) return;

      const updatedAgent = {
        ...currentAgent,
        availableTools: currentAgent.availableTools.filter(tool => tool !== toolNameToRemove),
      };
      updateAgent(agentNodeId, updatedAgent);
      setAgentOverride(agentNodeId, updatedAgent);
    },
    [currentAgent, agentNodeId, updateAgent, setAgentOverride]
  );

  // Filter available plugins to only show tools (not pipelines or agents)
  const toolPlugins = availablePlugins.filter(
    plugin => plugin.type !== 'pipeline' && plugin.type !== 'agent'
  );

  if (!isOpen || !currentAgent) {
    return null;
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50 backdrop-blur-sm">
      <div className="bg-white rounded-lg shadow-xl p-0 w-full max-w-2xl relative max-h-[80vh] flex flex-col">
        {/* Header */}
        <div className="flex justify-between items-center p-5 border-b border-gray-200">
          <h2 className="text-xl font-semibold text-gray-800">Tools for: {currentAgent.name}</h2>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-gray-600 transition-colors p-1 rounded-full"
            aria-label="Close modal"
          >
            <svg
              className="w-6 h-6"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
              xmlns="http://www.w3.org/2000/svg"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth="2"
                d="M6 18L18 6M6 6l12 12"
              ></path>
            </svg>
          </button>
        </div>

        {/* Body - Scrollable Content */}
        <div className="p-5 overflow-y-auto flex-grow">
          {/* Current Tools */}
          <section className="mb-6">
            <h3 className="text-lg font-medium text-gray-900 mb-3 border-b pb-2">
              Current Tools ({currentAgent.availableTools.length})
            </h3>
            <div className="space-y-2 max-h-48 overflow-y-auto p-1 bg-gray-50 rounded">
              {currentAgent.availableTools.length > 0 ? (
                currentAgent.availableTools.map(toolName => (
                  <div
                    key={toolName}
                    className="flex items-center justify-between p-2 bg-white border rounded-md shadow-sm"
                  >
                    <span className="flex items-center gap-2 text-sm text-gray-700">
                      🔧 {toolName}
                    </span>
                    <button
                      onClick={() => handleRemoveTool(toolName)}
                      className="text-red-500 hover:text-red-700 text-xs font-semibold p-1 rounded hover:bg-red-100 transition-colors"
                    >
                      Remove
                    </button>
                  </div>
                ))
              ) : (
                <p className="text-sm text-gray-500 italic p-2">No tools added yet.</p>
              )}
            </div>
          </section>

          {/* Available Tools */}
          <section>
            <h3 className="text-lg font-medium text-gray-900 mb-3 border-b pb-2">
              Available Tools
            </h3>
            <div className="space-y-2 max-h-64 overflow-y-auto">
              {toolPlugins
                .filter(plugin => !currentAgent.availableTools.includes(plugin.name))
                .map(plugin => (
                  <div
                    key={plugin.name}
                    className="p-3 border rounded-md hover:bg-gray-50 cursor-pointer"
                    onClick={() => handleAddTool(plugin.name)}
                  >
                    <div className="flex items-center justify-between">
                      <div>
                        <div className="font-medium text-sm">{plugin.name}</div>
                        {plugin.description && (
                          <div className="text-xs text-gray-500 mt-1">{plugin.description}</div>
                        )}
                      </div>
                      <button
                        onClick={e => {
                          e.stopPropagation();
                          handleAddTool(plugin.name);
                        }}
                        className="px-3 py-1 text-xs bg-blue-500 text-white rounded hover:bg-blue-600 transition-colors"
                      >
                        Add
                      </button>
                    </div>
                  </div>
                ))}
              {toolPlugins.filter(plugin => !currentAgent.availableTools.includes(plugin.name))
                .length === 0 && (
                <p className="text-sm text-gray-500 italic p-4 text-center">
                  All available tools have been added to this agent.
                </p>
              )}
            </div>
          </section>
        </div>

        {/* Footer */}
        <div className="flex justify-end items-center p-5 border-t border-gray-200 bg-gray-50">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md shadow-sm hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
};
