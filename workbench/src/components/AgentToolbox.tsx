// AgentToolbox component will be implemented here

import React, { useMemo, useState, useEffect } from 'react';
import { Plugin, NODE_COLORS, NodeType } from '../types';
import { Agent } from '../types/agent';
import { useWorkflowStore } from '../store/workflowStore';
import { fetchModelsFromGraphQL } from '../utils/modelFetcher';

interface AgentToolboxProps {
  selectedAgentId: string | null;
  availablePlugins: Plugin[];
  isLoading?: boolean;
  error?: string | null;
}

export const AgentToolbox: React.FC<AgentToolboxProps> = ({
  selectedAgentId,
  availablePlugins,
  isLoading,
  error,
}) => {
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
  const [selectedPluginType, setSelectedPluginType] = useState<NodeType | null>(null);
  const [defaultModel, setDefaultModel] = useState<string>('gpt-4');

  // Fetch default model on component mount
  useEffect(() => {
    const loadDefaultModel = async () => {
      try {
        const models = await fetchModelsFromGraphQL();
        if (models.length > 0) {
          setDefaultModel(models[0]); // Use first available model as default
        }
      } catch (error) {
        console.error('Failed to fetch models for default:', error);
        // Keep fallback default 'gpt-4'
      }
    };

    loadDefaultModel();
  }, []);

  const selectedAgent = useWorkflowStore(
    state => state.agentNodes.find(node => node.id === selectedAgentId)?.data.agent
  );

  // Filter out flow control plugins as they can't be agent tools
  const toolCompatiblePlugins = useMemo(
    () =>
      availablePlugins.filter(
        plugin => plugin.type !== NodeType.FlowConditional && plugin.type !== NodeType.FlowLoop
      ),
    [availablePlugins]
  );

  // Get unique categories from plugins
  const allCategories = [
    ...new Set(toolCompatiblePlugins.map(plugin => plugin.category || 'Uncategorized')),
  ];

  // Get unique plugin types (excluding flow control)
  const pluginTypes = [...new Set(toolCompatiblePlugins.map(plugin => plugin.type))];

  // Filter plugins based on search and filters
  const filteredPlugins = useMemo(() => {
    let currentPlugins = toolCompatiblePlugins;

    // Apply type filter
    if (selectedPluginType !== null) {
      currentPlugins = currentPlugins.filter(plugin => plugin.type === selectedPluginType);
    }

    // Apply category filter
    if (selectedCategory !== null) {
      currentPlugins = currentPlugins.filter(plugin => plugin.category === selectedCategory);
    }

    // Apply search filter
    if (searchTerm) {
      const lowerCaseSearchTerm = searchTerm.toLowerCase();
      currentPlugins = currentPlugins.filter(
        plugin =>
          plugin.name.toLowerCase().includes(lowerCaseSearchTerm) ||
          plugin.description.toLowerCase().includes(lowerCaseSearchTerm) ||
          plugin.category?.toLowerCase().includes(lowerCaseSearchTerm)
      );
    }

    return currentPlugins;
  }, [toolCompatiblePlugins, searchTerm, selectedPluginType, selectedCategory]);

  // Group plugins by category
  const pluginsByCategory = filteredPlugins.reduce(
    (acc, plugin) => {
      const category = plugin.category || 'Uncategorized';
      if (!acc[category]) {
        acc[category] = [];
      }
      acc[category].push(plugin);
      return acc;
    },
    {} as Record<string, Plugin[]>
  );

  // Create a new agent template
  const newAgentTemplate: Agent = {
    id: '',
    name: 'New Agent',
    description: 'A new AI agent',
    defaultModel: defaultModel,
    modelSettings: {
      temperature: 0.7,
      max_tokens: 2048,
      tool_choice: 'auto',
    },
    systemPrompt: 'You are a helpful AI assistant.',
    availableTools: [],
    handoffNames: [],
    mcpServers: ['praxis_server'],
    guardrails: [],
    historyStorage: 'sqlite',
  };

  const renderNewAgentCard = () => (
    <div
      draggable
      onDragStart={e => {
        e.dataTransfer.setData('application/reactflow', JSON.stringify(newAgentTemplate));
      }}
      className="p-4 cursor-move transition-all bg-gradient-to-r from-orange-500 to-orange-600 hover:shadow-lg mb-3 rounded-lg border-2 border-orange-700 text-white"
    >
      <div className="flex items-center gap-3 mb-2">
        <span className="text-2xl">🤖</span>
        <div className="text-lg font-bold">New Agent</div>
      </div>
      <div className="text-sm opacity-90">Drag to canvas to create a new AI agent</div>
    </div>
  );

  const renderPluginCard = (plugin: Plugin) => {
    const color = NODE_COLORS[plugin.type as NodeType] || '#78909C';
    const isAlreadyAdded = selectedAgent?.availableTools.includes(plugin.name);

    // Check if this is an agent plugin
    const isAgentPlugin = plugin.type === 'agent';

    // Check if any agents using this plugin are overridden
    const agentNodesUsingPlugin = useWorkflowStore
      .getState()
      .agentNodes.filter(node => node.data.agent.name === plugin.name);
    const hasOverriddenAgents = agentNodesUsingPlugin.some(node =>
      useWorkflowStore.getState().isAgentOverridden(node.id)
    );

    const handleDoubleClick = () => {
      if (isAgentPlugin) {
        // Find all agent nodes that use this plugin
        const state = useWorkflowStore.getState();
        const agentNodesUsingPlugin = state.agentNodes.filter(
          node => node.data.agent.name === plugin.name
        );

        if (agentNodesUsingPlugin.length > 0) {
          // If not in agent mode, switch to it first
          if (!state.agentMode) {
            state.setAgentMode(true);
          }
          // Agent nodes are already loaded, just need to switch mode
        } else {
          // No agents of this type exist yet, but we can still switch to agent mode
          if (!state.agentMode) {
            state.setAgentMode(true);
          }
        }
      }
    };

    return (
      <div
        key={plugin.name}
        draggable={!isAlreadyAdded}
        onDragStart={e => {
          if (!isAlreadyAdded) {
            e.dataTransfer.setData(
              'application/reactflow/tool',
              JSON.stringify({
                plugin,
                targetAgentId: selectedAgentId,
              })
            );
          }
        }}
        onDoubleClick={handleDoubleClick}
        className={`
          p-3 transition-all mb-2 rounded-md border
          ${
            isAlreadyAdded
              ? 'bg-gray-100 cursor-not-allowed opacity-60 border-gray-300'
              : isAgentPlugin
                ? 'bg-white cursor-pointer hover:shadow-md border-gray-200'
                : 'bg-white cursor-move hover:shadow-md border-gray-200'
          }
          ${hasOverriddenAgents ? 'border-purple-400 border-2' : ''}
        `}
      >
        <div className="flex items-center gap-2 mb-1">
          <span className="text-sm">🔧</span>
          <div className="text-sm font-medium text-gray-800 truncate" title={plugin.name}>
            {plugin.name}
          </div>
          {hasOverriddenAgents && (
            <span
              className="ml-auto text-xs bg-purple-100 text-purple-700 px-2 py-0.5 rounded"
              title="Has overridden configurations"
            >
              ✏️ Overridden
            </span>
          )}
          {isAlreadyAdded && (
            <span className="ml-auto text-xs bg-green-100 text-green-700 px-2 py-0.5 rounded">
              Added
            </span>
          )}
        </div>

        {plugin.description && (
          <div className="mt-1 text-xs text-gray-500 line-clamp-2" title={plugin.description}>
            {plugin.description}
          </div>
        )}

        <div className="flex items-center gap-2 mt-2">
          <span
            className="inline-flex items-center text-xs rounded px-1.5 py-0.5"
            style={{ backgroundColor: `${color}20`, color }}
          >
            {plugin.type.replace('flow-', '')}
          </span>
        </div>
      </div>
    );
  };

  return (
    <div className="flex flex-col h-full bg-white border-r border-gray-200 shadow-sm w-72">
      {/* Header */}
      <div className="p-4 border-b border-gray-200">
        <h2 className="mb-4 text-lg font-bold text-gray-800">
          {selectedAgent ? `Tools for: ${selectedAgent.name}` : 'Agent Builder'}
        </h2>

        {selectedAgent && (
          <>
            {/* Search box */}
            <div className="relative mb-3">
              <div className="absolute inset-y-0 left-0 flex items-center pl-3 pointer-events-none">
                <svg className="w-4 h-4 text-gray-400" viewBox="0 0 20 20" fill="currentColor">
                  <path
                    fillRule="evenodd"
                    d="M8 4a4 4 0 100 8 4 4 0 000-8zM2 8a6 6 0 1110.89 3.476l4.817 4.817a1 1 0 01-1.414 1.414l-4.816-4.816A6 6 0 012 8z"
                    clipRule="evenodd"
                  />
                </svg>
              </div>
              <input
                type="text"
                placeholder="Search tools..."
                className="w-full py-2 pl-10 pr-3 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-orange-500 focus:border-orange-500"
                value={searchTerm}
                onChange={e => setSearchTerm(e.target.value)}
              />
            </div>

            {/* Filters */}
            <div className="space-y-2">
              {/* Type filter */}
              <div>
                <div className="mb-1 text-xs font-medium text-gray-700">Filter by Type:</div>
                <div className="flex flex-wrap gap-1">
                  <button
                    onClick={() => setSelectedPluginType(null)}
                    className={`px-2 py-1 text-xs rounded-md transition-colors ${
                      selectedPluginType === null
                        ? 'bg-orange-600 text-white'
                        : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                    }`}
                  >
                    All
                  </button>
                  {pluginTypes.map(type => {
                    const color = NODE_COLORS[type as NodeType] || '#78909C';
                    return (
                      <button
                        key={type}
                        onClick={() =>
                          setSelectedPluginType(
                            type === selectedPluginType ? null : (type as NodeType)
                          )
                        }
                        className={`px-2 py-1 text-xs rounded-md transition-colors`}
                        style={{
                          backgroundColor: selectedPluginType === type ? '#ea580c' : `${color}20`,
                          color: selectedPluginType === type ? 'white' : color,
                        }}
                      >
                        <span className="capitalize">{type.replace('flow-', '')}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Category filter */}
              <div>
                <div className="mb-1 text-xs font-medium text-gray-700">Filter by Category:</div>
                <div className="flex flex-wrap gap-1">
                  <button
                    onClick={() => setSelectedCategory(null)}
                    className={`px-2 py-1 text-xs rounded-md transition-colors ${
                      selectedCategory === null
                        ? 'bg-orange-600 text-white'
                        : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                    }`}
                  >
                    All
                  </button>
                  {allCategories.map(category => (
                    <button
                      key={category}
                      onClick={() =>
                        setSelectedCategory(category === selectedCategory ? null : category)
                      }
                      className={`px-2 py-1 text-xs rounded-md transition-colors ${
                        selectedCategory === category
                          ? 'bg-orange-600 text-white'
                          : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                      }`}
                    >
                      {category}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Content */}
      <div className="flex-grow overflow-y-auto p-3">
        {/* Loading State */}
        {isLoading && (
          <div className="flex items-center justify-center h-full">
            <div className="text-center text-gray-500">
              <svg
                className="w-8 h-8 mx-auto mb-2 text-gray-400 animate-spin"
                xmlns="http://www.w3.org/2000/svg"
                fill="none"
                viewBox="0 0 24 24"
              >
                <circle
                  className="opacity-25"
                  cx="12"
                  cy="12"
                  r="10"
                  stroke="currentColor"
                  strokeWidth="4"
                ></circle>
                <path
                  className="opacity-75"
                  fill="currentColor"
                  d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                ></path>
              </svg>
              Loading...
            </div>
          </div>
        )}

        {/* Error State */}
        {!isLoading && error && (
          <div className="p-4 text-sm text-red-700 bg-red-100 border border-red-400 rounded">
            <p className="font-semibold">Error:</p>
            <p>{error}</p>
          </div>
        )}

        {/* Content when not loading and no error */}
        {!isLoading && !error && (
          <>
            {!selectedAgent ? (
              // Show only "New Agent" card when no agent is selected
              <div>
                {renderNewAgentCard()}
                <div className="mt-4 p-4 bg-gray-50 rounded-lg text-sm text-gray-600">
                  <p className="font-semibold mb-2">Getting Started:</p>
                  <ol className="list-decimal list-inside space-y-1">
                    <li>Drag "New Agent" to create an agent</li>
                    <li>Click the gear icon to configure it</li>
                    <li>Select the agent to add tools</li>
                    <li>Connect agents to define handoffs</li>
                  </ol>
                </div>
              </div>
            ) : (
              // Show available tools when agent is selected
              <>
                <div className="mb-4 p-3 bg-orange-50 rounded-lg border border-orange-200">
                  <div className="text-sm font-medium text-orange-800 mb-1">
                    Selected Agent: {selectedAgent.name}
                  </div>
                  <div className="text-xs text-orange-600">
                    {selectedAgent.availableTools.length} tool
                    {selectedAgent.availableTools.length !== 1 ? 's' : ''} configured
                  </div>
                </div>

                {Object.entries(pluginsByCategory).length > 0 ? (
                  Object.entries(pluginsByCategory).map(([category, pluginsInCategory]) => (
                    <div key={category} className="mb-4">
                      <div className="flex items-center gap-1 mb-2">
                        <h3 className="text-sm font-medium text-gray-700">{category}</h3>
                        <span className="ml-auto text-xs rounded-full px-2 py-0.5 bg-gray-100">
                          {pluginsInCategory.length}
                        </span>
                      </div>
                      <div className="space-y-2">{pluginsInCategory.map(renderPluginCard)}</div>
                    </div>
                  ))
                ) : (
                  <div className="text-center text-gray-500 py-8">
                    <svg
                      className="w-8 h-8 mx-auto mb-2 text-gray-300"
                      fill="none"
                      viewBox="0 0 24 24"
                      stroke="currentColor"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth={1.5}
                        d="M9.172 16.172a4 4 0 015.656 0M9 10h.01M15 10h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
                      />
                    </svg>
                    <div className="text-sm">No tools match your filters</div>
                    <button
                      onClick={() => {
                        setSearchTerm('');
                        setSelectedCategory(null);
                        setSelectedPluginType(null);
                      }}
                      className="mt-1 text-xs text-orange-500 hover:underline"
                    >
                      Clear all filters
                    </button>
                  </div>
                )}
              </>
            )}
          </>
        )}
      </div>

      {/* Footer */}
      <div className="p-3 border-t border-gray-200 bg-gray-50">
        <div className="text-xs text-center text-gray-500">
          {selectedAgent
            ? 'Drag tools to agent configuration to add them'
            : 'Drag "New Agent" onto the canvas to start'}
        </div>
      </div>
    </div>
  );
};
