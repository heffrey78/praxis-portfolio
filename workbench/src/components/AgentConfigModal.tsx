import React, { useState, useEffect, useCallback } from 'react';
import { Agent, McpServerConfig } from '../types/agent';
import { useWorkflowStore } from '../store/workflowStore';
import { Plugin } from '../types';
import { testMcpConnection, validateMcpConfig, getExampleMcpConfigs } from '../utils/mcpUtils';

interface AgentConfigModalProps {
  isOpen: boolean;
  onClose: () => void;
  agentNodeId: string | null;
  availablePlugins: Plugin[];
}

export const AgentConfigModal: React.FC<AgentConfigModalProps> = ({
  isOpen,
  onClose,
  agentNodeId,
  availablePlugins,
}) => {
  const agentNodes = useWorkflowStore(state => state.agentNodes);
  const updateAgent = useWorkflowStore(state => state.updateAgent);
  const setAgentOverride = useWorkflowStore(state => state.setAgentOverride);
  const clearAgentOverride = useWorkflowStore(state => state.clearAgentOverride);
  const isAgentOverridden = useWorkflowStore(state => state.isAgentOverridden);

  const [formData, setFormData] = useState<Agent | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Get current agent data
  const currentAgent = agentNodeId ? agentNodes.find(n => n.id === agentNodeId)?.data.agent : null;
  const isOverridden = agentNodeId ? isAgentOverridden(agentNodeId) : false;

  useEffect(() => {
    if (isOpen && agentNodeId && currentAgent) {
      setFormData({ ...currentAgent });
      setError(null);
    } else if (isOpen && agentNodeId && !currentAgent) {
      setError('Agent data not found.');
      setFormData(null);
    } else if (!isOpen) {
      setFormData(null);
      setError(null);
    }
  }, [isOpen, agentNodeId, currentAgent]);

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

  const handleSave = useCallback(() => {
    if (!formData || !agentNodeId) {
      setError('Form data or agent ID is missing.');
      return;
    }
    if (!formData.name.trim()) {
      setError('Agent name is required');
      return;
    }
    if (!formData.systemPrompt.trim()) {
      setError('System prompt is required');
      return;
    }

    updateAgent(agentNodeId, formData);
    // Mark this agent as overridden
    setAgentOverride(agentNodeId, formData);
    onClose();
  }, [formData, agentNodeId, updateAgent, setAgentOverride, onClose]);

  const handleResetToDefault = useCallback(() => {
    if (!agentNodeId) return;

    if (
      window.confirm(
        'Are you sure you want to reset this agent to its default configuration? This will remove all customizations.'
      )
    ) {
      // Clear the override
      clearAgentOverride(agentNodeId);

      // Find the original agent data from the current agent config
      // This should reset to the original configuration
      if (currentAgent) {
        // Reset form data to current agent (which should be the original after clearing override)
        setFormData({ ...currentAgent });
        updateAgent(agentNodeId, currentAgent);
      }

      onClose();
    }
  }, [agentNodeId, clearAgentOverride, currentAgent, updateAgent, onClose]);

  const handleInputChange = useCallback((field: keyof Agent, value: any) => {
    setFormData(prev => (prev ? { ...prev, [field]: value } : null));
    setError(null);
  }, []);

  const handleModelSettingsChange = useCallback(
    (setting: keyof Agent['modelSettings'], value: any) => {
      setFormData(prev =>
        prev
          ? {
              ...prev,
              modelSettings: { ...prev.modelSettings, [setting]: value },
            }
          : null
      );
      setError(null);
    },
    []
  );

  const [showToolSelector, setShowToolSelector] = useState(false);
  const [showMcpServerForm, setShowMcpServerForm] = useState(false);
  const [newMcpServer, setNewMcpServer] = useState({
    name: '',
    transport: 'sse' as 'sse' | 'stdio' | 'http',
    url: '',
    command: '',
    args: [] as string[],
    env: {} as Record<string, string>,
    authType: 'none' as 'none' | 'bearer' | 'header',
    authHeaderName: 'Authorization',
    authToken: '',
    tools: [] as string[],
    cacheToolsList: true,
  });
  const [mcpTestResult, setMcpTestResult] = useState<{ success: boolean; message: string } | null>(
    null
  );
  const [isTesting, setIsTesting] = useState(false);

  const handleAddTool = (toolName: string) => {
    if (!formData) return;
    if (!formData.availableTools.includes(toolName)) {
      handleInputChange('availableTools', [...formData.availableTools, toolName]);
    }
    setShowToolSelector(false);
  };

  const handleRemoveTool = (toolNameToRemove: string) => {
    if (!formData) return;
    handleInputChange(
      'availableTools',
      formData.availableTools.filter(tool => tool !== toolNameToRemove)
    );
  };

  const handleTestMcpConnection = async () => {
    setIsTesting(true);
    setMcpTestResult(null);

    // Validate configuration first
    const validationErrors = validateMcpConfig(newMcpServer);
    if (validationErrors.length > 0) {
      setMcpTestResult({
        success: false,
        message: validationErrors.join(', '),
      });
      setIsTesting(false);
      return;
    }

    // Create server config for testing
    const serverConfig: McpServerConfig = {
      name: newMcpServer.name.trim(),
      transport: newMcpServer.transport,
      ...(newMcpServer.transport === 'sse' || newMcpServer.transport === 'http'
        ? {
            url: newMcpServer.url,
            ...(newMcpServer.authType !== 'none' &&
              newMcpServer.authToken && {
                auth: {
                  type: newMcpServer.authType,
                  token: newMcpServer.authToken,
                  ...(newMcpServer.authType === 'header' && {
                    headerName: newMcpServer.authHeaderName,
                  }),
                },
              }),
          }
        : {}),
      ...(newMcpServer.transport === 'stdio' && {
        command: newMcpServer.command,
        args: newMcpServer.args.filter(arg => arg.trim()),
      }),
      ...(Object.keys(newMcpServer.env).length > 0 && { env: newMcpServer.env }),
      ...(newMcpServer.tools.length > 0 && { tools: newMcpServer.tools }),
      cacheToolsList: newMcpServer.cacheToolsList,
    };

    try {
      const result = await testMcpConnection(serverConfig);
      setMcpTestResult({
        success: result.success,
        message: result.success
          ? `Connection successful! ${result.tools?.length || 0} tools available.`
          : result.error || 'Connection failed',
      });
    } catch (error) {
      setMcpTestResult({
        success: false,
        message: error instanceof Error ? error.message : 'Unknown error occurred',
      });
    } finally {
      setIsTesting(false);
    }
  };

  const handleAddMcpServer = () => {
    if (!formData || !newMcpServer.name.trim()) return;

    // Validate configuration
    const validationErrors = validateMcpConfig(newMcpServer);
    if (validationErrors.length > 0) {
      setError(validationErrors.join(', '));
      return;
    }

    // Check if server with this name already exists
    const existingServerNames = formData.mcpServers.map(server =>
      typeof server === 'string' ? server : server.name
    );

    if (existingServerNames.includes(newMcpServer.name.trim())) {
      setError('MCP server with this name already exists');
      return;
    }

    // Create the server configuration object
    const serverConfig: McpServerConfig = {
      name: newMcpServer.name.trim(),
      transport: newMcpServer.transport,
      ...(newMcpServer.transport === 'sse' || newMcpServer.transport === 'http'
        ? {
            url: newMcpServer.url,
            ...(newMcpServer.authType !== 'none' &&
              newMcpServer.authToken && {
                auth: {
                  type: newMcpServer.authType,
                  token: newMcpServer.authToken,
                  ...(newMcpServer.authType === 'header' && {
                    headerName: newMcpServer.authHeaderName,
                  }),
                },
              }),
          }
        : {}),
      ...(newMcpServer.transport === 'stdio' && {
        command: newMcpServer.command,
        args: newMcpServer.args.filter(arg => arg.trim()),
      }),
      ...(Object.keys(newMcpServer.env).length > 0 && { env: newMcpServer.env }),
      ...(newMcpServer.tools.length > 0 && { tools: newMcpServer.tools }),
      cacheToolsList: newMcpServer.cacheToolsList,
    };

    handleInputChange('mcpServers', [...formData.mcpServers, serverConfig]);

    // Reset form
    setNewMcpServer({
      name: '',
      transport: 'sse',
      url: '',
      command: '',
      args: [],
      env: {},
      authType: 'none',
      authHeaderName: 'Authorization',
      authToken: '',
      tools: [],
      cacheToolsList: true,
    });
    setMcpTestResult(null);
    setShowMcpServerForm(false);
  };

  const handleRemoveMcpServer = (serverToRemove: string | McpServerConfig) => {
    if (!formData) return;
    const serverName = typeof serverToRemove === 'string' ? serverToRemove : serverToRemove.name;
    handleInputChange(
      'mcpServers',
      formData.mcpServers.filter(server => {
        const currentName = typeof server === 'string' ? server : server.name;
        return currentName !== serverName;
      })
    );
  };

  const handleMcpServerFieldChange = (field: string, value: any) => {
    setNewMcpServer(prev => ({ ...prev, [field]: value }));
  };

  const handleAddArg = () => {
    setNewMcpServer(prev => ({ ...prev, args: [...prev.args, ''] }));
  };

  const handleUpdateArg = (index: number, value: string) => {
    setNewMcpServer(prev => ({
      ...prev,
      args: prev.args.map((arg, i) => (i === index ? value : arg)),
    }));
  };

  const handleRemoveArg = (index: number) => {
    setNewMcpServer(prev => ({
      ...prev,
      args: prev.args.filter((_, i) => i !== index),
    }));
  };

  const handleAddEnvVar = () => {
    const key = prompt('Enter environment variable name:');
    if (key && key.trim()) {
      setNewMcpServer(prev => ({ ...prev, env: { ...prev.env, [key.trim()]: '' } }));
    }
  };

  const handleUpdateEnvVar = (key: string, value: string) => {
    setNewMcpServer(prev => ({ ...prev, env: { ...prev.env, [key]: value } }));
  };

  const handleRemoveEnvVar = (key: string) => {
    setNewMcpServer(prev => {
      const newEnv = { ...prev.env };
      delete newEnv[key];
      return { ...prev, env: newEnv };
    });
  };

  // Filter available plugins to only show plugins (not pipelines or agents)
  const toolPlugins = availablePlugins.filter(
    plugin => plugin.type !== 'pipeline' && plugin.type !== 'agent'
  );

  if (!isOpen || !formData) {
    // Still show modal structure if isOpen but formData is null (e.g. error state)
    if (isOpen && error) {
      return (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50 backdrop-blur-sm">
          <div className="bg-white rounded-lg shadow-xl p-6 w-full max-w-2xl relative">
            <button
              onClick={onClose}
              className="absolute top-3 right-3 text-gray-400 hover:text-gray-600"
            >
              &times;
            </button>
            <h2 className="text-xl font-semibold mb-4 text-gray-800">Error</h2>
            <p className="text-red-500">{error}</p>
          </div>
        </div>
      );
    }
    return null;
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50 backdrop-blur-sm">
      <div className="bg-white rounded-lg shadow-xl p-0 w-full max-w-3xl relative max-h-[90vh] flex flex-col">
        {/* Header */}
        <div className="flex justify-between items-center p-5 border-b border-gray-200">
          <h2 className="text-xl font-semibold text-gray-800">Configure Agent: {formData.name}</h2>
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

        {error && (
          <div className="m-4 bg-red-100 border-l-4 border-red-500 text-red-700 p-4" role="alert">
            <p className="font-bold">Error</p>
            <p>{error}</p>
          </div>
        )}

        {/* Body - Scrollable Content */}
        <div className="p-5 overflow-y-auto flex-grow space-y-6">
          {/* General Settings */}
          <section>
            <h3 className="text-lg font-medium text-gray-900 mb-3 border-b pb-2">
              General Settings
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label htmlFor="agentName" className="block text-sm font-medium text-gray-700 mb-1">
                  Name <span className="text-red-500">*</span>
                </label>
                <input
                  type="text"
                  id="agentName"
                  value={formData.name}
                  onChange={e => handleInputChange('name', e.target.value)}
                  className="form-input"
                />
              </div>
              <div>
                <label
                  htmlFor="defaultModel"
                  className="block text-sm font-medium text-gray-700 mb-1"
                >
                  Model
                </label>
                <select
                  id="defaultModel"
                  value={formData.defaultModel}
                  onChange={e => handleInputChange('defaultModel', e.target.value)}
                  className="form-select"
                >
                  <option value="gpt-4">GPT-4</option>
                  <option value="gpt-3.5-turbo">GPT-3.5 Turbo</option>
                  <option value="claude-3">Claude 3</option>
                  {/* Add other models as needed */}
                </select>
              </div>
              <div>
                <label
                  htmlFor="historyStorage"
                  className="block text-sm font-medium text-gray-700 mb-1"
                >
                  History Storage
                </label>
                <select
                  id="historyStorage"
                  value={formData.historyStorage}
                  onChange={e => handleInputChange('historyStorage', e.target.value)}
                  className="form-select"
                >
                  <option value="sqlite">SQLite</option>
                  <option value="file">File</option>
                </select>
              </div>
              <div>
                <label
                  htmlFor="agentDescription"
                  className="block text-sm font-medium text-gray-700 mb-1"
                >
                  Description
                </label>
                <input
                  type="text"
                  id="agentDescription"
                  value={formData.description}
                  onChange={e => handleInputChange('description', e.target.value)}
                  className="form-input"
                />
              </div>
            </div>
          </section>

          {/* Model Settings */}
          <section>
            <h3 className="text-lg font-medium text-gray-900 mb-3 border-b pb-2">Model Settings</h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label htmlFor="modelTemp" className="block text-sm font-medium text-gray-700 mb-1">
                  Temperature
                </label>
                <input
                  type="number"
                  id="modelTemp"
                  value={formData.modelSettings.temperature || 0.7}
                  onChange={e =>
                    handleModelSettingsChange('temperature', parseFloat(e.target.value))
                  }
                  step="0.1"
                  min="0"
                  max="2"
                  className="form-input"
                />
              </div>
              <div>
                <label htmlFor="maxTokens" className="block text-sm font-medium text-gray-700 mb-1">
                  Max Tokens
                </label>
                <input
                  type="number"
                  id="maxTokens"
                  value={formData.modelSettings.max_tokens || 2048}
                  onChange={e => handleModelSettingsChange('max_tokens', parseInt(e.target.value))}
                  step="1"
                  min="1"
                  className="form-input"
                />
              </div>
              <div>
                <label
                  htmlFor="toolChoice"
                  className="block text-sm font-medium text-gray-700 mb-1"
                >
                  Tool Choice
                </label>
                <select
                  id="toolChoice"
                  value={formData.modelSettings.tool_choice || 'auto'}
                  onChange={e => handleModelSettingsChange('tool_choice', e.target.value)}
                  className="form-select"
                >
                  <option value="auto">Auto</option>
                  <option value="required">Required</option>
                  <option value="none">None</option>
                </select>
              </div>
            </div>
          </section>

          {/* System Prompt */}
          <section>
            <h3 className="text-lg font-medium text-gray-900 mb-3 border-b pb-2">
              System Prompt <span className="text-red-500">*</span>
            </h3>
            <textarea
              value={formData.systemPrompt}
              onChange={e => handleInputChange('systemPrompt', e.target.value)}
              placeholder="You are a helpful assistant..."
              rows={10}
              className="form-textarea w-full font-mono text-sm"
            />
            <div className="mt-1 text-xs text-right text-gray-500">
              {formData.systemPrompt.length} characters
            </div>
          </section>

          {/* Tools Section */}
          <section>
            <h3 className="text-lg font-medium text-gray-900 mb-3 border-b pb-2">
              Tools ({formData.availableTools.length})
            </h3>
            <div className="space-y-2 mb-3 max-h-48 overflow-y-auto p-1 bg-gray-50 rounded">
              {formData.availableTools.length > 0 ? (
                formData.availableTools.map(toolName => (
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
            <button
              onClick={() => setShowToolSelector(true)}
              className="px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600 text-sm transition-colors flex items-center gap-2 focus:outline-none focus:ring-2 focus:ring-blue-300"
            >
              <svg
                className="w-4 h-4"
                fill="currentColor"
                viewBox="0 0 20 20"
                xmlns="http://www.w3.org/2000/svg"
              >
                <path
                  fillRule="evenodd"
                  d="M10 5a1 1 0 011 1v3h3a1 1 0 110 2h-3v3a1 1 0 11-2 0v-3H6a1 1 0 110-2h3V6a1 1 0 011-1z"
                  clipRule="evenodd"
                ></path>
              </svg>
              Add Tool
            </button>

            {/* Tool Selector Modal */}
            {showToolSelector && (
              <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50">
                <div className="bg-white rounded-lg shadow-xl p-6 w-full max-w-md max-h-[80vh] overflow-hidden flex flex-col">
                  <h3 className="text-lg font-semibold mb-4">Select Tools to Add</h3>
                  <div className="flex-grow overflow-y-auto">
                    <div className="space-y-2">
                      {toolPlugins
                        .filter(plugin => !formData.availableTools.includes(plugin.name))
                        .map(plugin => (
                          <div
                            key={plugin.name}
                            className="p-3 border rounded-md hover:bg-gray-50 cursor-pointer"
                            onClick={() => handleAddTool(plugin.name)}
                          >
                            <div className="font-medium text-sm">{plugin.name}</div>
                            {plugin.description && (
                              <div className="text-xs text-gray-500 mt-1">{plugin.description}</div>
                            )}
                          </div>
                        ))}
                    </div>
                  </div>
                  <div className="mt-4 flex justify-end">
                    <button
                      onClick={() => setShowToolSelector(false)}
                      className="px-4 py-2 text-sm text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-md"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              </div>
            )}
          </section>

          {/* MCP Servers Section */}
          <section>
            <h3 className="text-lg font-medium text-gray-900 mb-3 border-b pb-2">
              MCP Servers ({formData.mcpServers.length})
            </h3>
            <div className="space-y-2 mb-3 max-h-48 overflow-y-auto p-1 bg-gray-50 rounded">
              {formData.mcpServers.length > 0 ? (
                formData.mcpServers.map((server, index) => {
                  const serverName = typeof server === 'string' ? server : server.name;
                  const serverTransport = typeof server === 'string' ? 'unknown' : server.transport;
                  return (
                    <div
                      key={`${serverName}-${index}`}
                      className="flex items-center justify-between p-2 bg-white border rounded-md shadow-sm"
                    >
                      <div className="flex flex-col">
                        <span className="flex items-center gap-2 text-sm text-gray-700">
                          ☁️ {serverName}
                        </span>
                        {typeof server !== 'string' && (
                          <span className="text-xs text-gray-500 ml-6">
                            {serverTransport} • {server.url || server.command || 'No endpoint'}
                          </span>
                        )}
                      </div>
                      <button
                        onClick={() => handleRemoveMcpServer(server)}
                        className="text-red-500 hover:text-red-700 text-xs font-semibold p-1 rounded hover:bg-red-100 transition-colors"
                      >
                        Remove
                      </button>
                    </div>
                  );
                })
              ) : (
                <p className="text-sm text-gray-500 italic p-2">No MCP servers added yet.</p>
              )}
            </div>
            <button
              onClick={() => setShowMcpServerForm(true)}
              className="px-4 py-2 bg-green-500 text-white rounded hover:bg-green-600 text-sm transition-colors flex items-center gap-2 focus:outline-none focus:ring-2 focus:ring-green-300"
            >
              <svg
                className="w-4 h-4"
                fill="currentColor"
                viewBox="0 0 20 20"
                xmlns="http://www.w3.org/2000/svg"
              >
                <path
                  fillRule="evenodd"
                  d="M10 5a1 1 0 011 1v3h3a1 1 0 110 2h-3v3a1 1 0 11-2 0v-3H6a1 1 0 110-2h3V6a1 1 0 011-1z"
                  clipRule="evenodd"
                ></path>
              </svg>
              Add MCP Server
            </button>

            {/* MCP Server Form Modal */}
            {showMcpServerForm && (
              <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50">
                <div className="bg-white rounded-lg shadow-xl p-6 w-full max-w-md">
                  <h3 className="text-lg font-semibold mb-4">Add MCP Server</h3>
                  <div className="mb-4">
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Server Name
                    </label>
                    <input
                      type="text"
                      value={newMcpServer.name}
                      onChange={e => handleMcpServerFieldChange('name', e.target.value)}
                      placeholder="Enter MCP server name..."
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-green-500"
                      autoFocus
                    />
                  </div>
                  <div className="mb-4">
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Transport
                    </label>
                    <select
                      value={newMcpServer.transport}
                      onChange={e =>
                        handleMcpServerFieldChange(
                          'transport',
                          e.target.value as 'sse' | 'stdio' | 'http'
                        )
                      }
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-green-500"
                    >
                      <option value="sse">SSE</option>
                      <option value="stdio">stdio</option>
                      <option value="http">HTTP</option>
                    </select>
                  </div>
                  <div className="mb-4">
                    <label className="block text-sm font-medium text-gray-700 mb-2">URL</label>
                    <input
                      type="text"
                      value={newMcpServer.url}
                      onChange={e => handleMcpServerFieldChange('url', e.target.value)}
                      placeholder="Enter URL..."
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-green-500"
                    />
                  </div>
                  <div className="mb-4">
                    <label className="block text-sm font-medium text-gray-700 mb-2">Command</label>
                    <input
                      type="text"
                      value={newMcpServer.command}
                      onChange={e => handleMcpServerFieldChange('command', e.target.value)}
                      placeholder="Enter command..."
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-green-500"
                    />
                  </div>
                  <div className="mb-4">
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Arguments
                    </label>
                    <div className="space-y-2">
                      {newMcpServer.args.map((arg, index) => (
                        <div key={index} className="flex items-center gap-2">
                          <input
                            type="text"
                            value={arg}
                            onChange={e => handleUpdateArg(index, e.target.value)}
                            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-green-500"
                          />
                          <button
                            onClick={() => handleRemoveArg(index)}
                            className="text-red-500 hover:text-red-700 text-xs font-semibold p-1 rounded hover:bg-red-100 transition-colors"
                          >
                            Remove
                          </button>
                        </div>
                      ))}
                    </div>
                    <button
                      onClick={handleAddArg}
                      className="text-blue-500 hover:text-blue-700 text-xs font-semibold p-1 rounded hover:bg-blue-100 transition-colors"
                    >
                      Add Argument
                    </button>
                  </div>
                  <div className="mb-4">
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Environment Variables
                    </label>
                    <div className="space-y-2">
                      {Object.entries(newMcpServer.env).map(([key, value]) => (
                        <div key={key} className="flex items-center gap-2">
                          <input
                            type="text"
                            value={key}
                            onChange={e => handleUpdateEnvVar(key, e.target.value)}
                            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-green-500"
                          />
                          <input
                            type="text"
                            value={value}
                            onChange={e => handleUpdateEnvVar(key, e.target.value)}
                            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-green-500"
                          />
                          <button
                            onClick={() => handleRemoveEnvVar(key)}
                            className="text-red-500 hover:text-red-700 text-xs font-semibold p-1 rounded hover:bg-red-100 transition-colors"
                          >
                            Remove
                          </button>
                        </div>
                      ))}
                    </div>
                    <button
                      onClick={handleAddEnvVar}
                      className="text-blue-500 hover:text-blue-700 text-xs font-semibold p-1 rounded hover:bg-blue-100 transition-colors"
                    >
                      Add Environment Variable
                    </button>
                  </div>
                  <div className="mb-4">
                    <label className="block text-sm font-medium text-gray-700 mb-2">Tools</label>
                    <div className="space-y-2">
                      {newMcpServer.tools.map((tool, index) => (
                        <div key={index} className="flex items-center gap-2">
                          <input
                            type="text"
                            value={tool}
                            onChange={e => handleUpdateArg(index, e.target.value)}
                            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-green-500"
                          />
                          <button
                            onClick={() => handleRemoveArg(index)}
                            className="text-red-500 hover:text-red-700 text-xs font-semibold p-1 rounded hover:bg-red-100 transition-colors"
                          >
                            Remove
                          </button>
                        </div>
                      ))}
                    </div>
                    <button
                      onClick={() => handleUpdateArg(newMcpServer.args.length, '')}
                      className="text-blue-500 hover:text-blue-700 text-xs font-semibold p-1 rounded hover:bg-blue-100 transition-colors"
                    >
                      Add Tool
                    </button>
                  </div>
                  <div className="mb-4">
                    <label className="block text-sm font-medium text-gray-700 mb-2">
                      Cache Tools List
                    </label>
                    <input
                      type="checkbox"
                      checked={newMcpServer.cacheToolsList}
                      onChange={e => handleMcpServerFieldChange('cacheToolsList', e.target.checked)}
                    />
                  </div>
                  <div className="flex justify-end gap-3">
                    <button
                      onClick={() => {
                        setShowMcpServerForm(false);
                        setNewMcpServer({
                          name: '',
                          transport: 'sse',
                          url: '',
                          command: '',
                          args: [],
                          env: {},
                          authType: 'none',
                          authHeaderName: 'Authorization',
                          authToken: '',
                          tools: [],
                          cacheToolsList: true,
                        });
                      }}
                      className="px-4 py-2 text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-md transition-colors"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={handleAddMcpServer}
                      className="px-4 py-2 text-white bg-green-600 hover:bg-green-700 rounded-md transition-colors"
                    >
                      Add Server
                    </button>
                  </div>
                </div>
              </div>
            )}
          </section>

          {/* Guardrails Section */}
          <section>
            <h3 className="text-lg font-medium text-gray-900 mb-3 border-b pb-2">
              Guardrails ({formData.guardrails.length})
            </h3>
            <div className="text-sm text-gray-500">
              Guardrail configuration will be added in a future update.
            </div>
          </section>
        </div>

        {/* Footer - Action Buttons */}
        <div className="flex justify-between items-center p-5 border-t border-gray-200 bg-gray-50">
          <div className="flex items-center">
            {isOverridden && (
              <button
                type="button"
                onClick={handleResetToDefault}
                className="px-4 py-2 text-sm font-medium text-red-700 bg-red-100 border border-red-300 rounded-md shadow-sm hover:bg-red-200 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500"
              >
                Reset to Default
              </button>
            )}
          </div>
          <div className="flex space-x-3">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md shadow-sm hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handleSave}
              className="inline-flex justify-center px-4 py-2 text-sm font-medium text-white bg-indigo-600 border border-transparent rounded-md shadow-sm hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
            >
              Save Configuration
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
