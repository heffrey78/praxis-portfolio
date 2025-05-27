import React, { useCallback, useRef, useState, useMemo, useEffect } from 'react';
import ReactFlow, {
  Background,
  Controls,
  ReactFlowProvider,
  useReactFlow,
  Connection,
  Edge,
  Node,
  Panel,
  ConnectionLineType,
  MiniMap,
  DefaultEdgeOptions,
  NodeChange,
  EdgeChange,
  MarkerType,
} from 'reactflow';
import 'reactflow/dist/style.css';

import { PluginNode } from './components/PluginNode';
import { PluginPanel } from './components/PluginPanel';
import { ImportModal } from './components/ImportModal';
import { ConfigurationModal } from './components/ConfigurationModal';
import { Plugin, NodeType, NODE_COLORS, PluginNodeData as PipelinePluginNodeData } from './types';
import { Agent, AgentNodeData, HistoryStorageType } from './types/agent';
import { useWorkflowStore } from './store/workflowStore';
import { convertReactFlowToYaml } from './utils/workflowConverter';
import { saveYamlFile } from './utils/fileUtils';
import { AgentNode } from './components/AgentNode';
import { AgentConfigModal } from './components/AgentConfigModal';
import { AgentToolbox } from './components/AgentToolbox';
import { canConnectTypes } from './utils/compatibilityUtils';
import { fetchAllFromGraphQL, fetchFullAgentConfiguration } from './utils/pluginFetcher';

// Create a context for passing availablePlugins to AgentNode
interface PluginsContextValue {
  plugins: Plugin[];
  isLoading: boolean;
  error: string | null;
}

const PluginsContext = React.createContext<PluginsContextValue>({
  plugins: [],
  isLoading: true,
  error: null,
});

// Stable wrapper component for AgentNode
const AgentNodeWrapper = (props: any) => {
  const { plugins } = React.useContext(PluginsContext);
  return <AgentNode {...props} availablePlugins={plugins} />;
};

// Define node types outside of component to prevent React Flow warnings
const nodeTypes = {
  plugin: PluginNode,
  agent: AgentNodeWrapper,
};

// Set default edge options
const defaultEdgeOptions: DefaultEdgeOptions = {
  type: 'smoothstep',
  animated: false, // Disable by default for cleaner look
  style: {
    strokeWidth: 2,
    stroke: '#64748b',
    strokeLinecap: 'round',
    strokeLinejoin: 'round',
  },
  markerEnd: {
    type: MarkerType.ArrowClosed,
    width: 14,
    height: 14,
    color: '#64748b',
  },
  labelShowBg: true,
  labelBgPadding: [6, 3] as [number, number],
  labelBgBorderRadius: 6,
  labelBgStyle: {
    fill: 'rgba(255, 255, 255, 0.95)',
    fillOpacity: 0.95,
    stroke: 'rgba(0, 0, 0, 0.1)',
    strokeWidth: 1,
  },
  labelStyle: {
    fill: '#374151',
    fontSize: 11,
    fontWeight: 600,
    letterSpacing: '0.025em',
  },
};

// Stable edge style objects to prevent React Flow warnings
const agentEdgeStyle = {
  strokeWidth: 2,
  stroke: '#f97316',
  strokeLinecap: 'round' as const,
  strokeLinejoin: 'round' as const,
};

const pipelineEdgeStyle = {
  strokeWidth: 2,
  stroke: '#64748b',
  strokeLinecap: 'round' as const,
  strokeLinejoin: 'round' as const,
};

const agentMarkerEnd = {
  type: MarkerType.ArrowClosed,
  width: 14,
  height: 14,
  color: '#f97316',
};

const pipelineMarkerEnd = {
  type: MarkerType.ArrowClosed,
  width: 14,
  height: 14,
  color: '#64748b',
};

const agentMarkerStart = {
  type: MarkerType.ArrowClosed,
  width: 14,
  height: 14,
  color: '#f97316',
};

function WorkflowBuilder() {
  const { project, fitView } = useReactFlow();
  const reactFlowWrapper = useRef<HTMLDivElement>(null);

  const store = useWorkflowStore();
  const {
    nodes,
    edges,
    selectedNodeId,
    configNodeId,
    isSmartBuilderActive,
    onNodesChange,
    onEdgesChange,
    addConnection: storeAddConnection,
    clearWorkflow: storeClearWorkflow,
    toggleSmartBuilder,
    setConfigNodeId: storeSetConfigNodeId,
    updateNodeConfiguration: storeUpdateNodeConfiguration,
    workflowId,
    workflowName,
    workflowDescription,
    agentMode,
    agentNodes,
    agentEdges,
    setAgentMode,
    selectedAgentId,
    addNode: storeAddPipelineNode,
    addAgent: storeAddAgent,
    exportAgentConfig: storeExportAgentConfig,
  } = store;

  // Get plugins from context
  const {
    plugins: availablePlugins,
    isLoading: isLoadingPlugins,
    error: pluginFetchError,
  } = React.useContext(PluginsContext);

  // --- URL Parameter Handling --- //
  useEffect(() => {
    // Parse URL parameters on mount
    const params = new URLSearchParams(window.location.search);
    const mode = params.get('mode');
    const agentName = params.get('agent');

    if (mode === 'agent') {
      setAgentMode(true);
      if (agentName) {
        // Load the agent configuration by name
        fetchFullAgentConfiguration(agentName).then(agentConfig => {
          if (agentConfig) {
            const importConfig = {
              default_agent_name: agentConfig.defaultAgentName,
              history_storage: 'sqlite' as const,
              mcp_servers: {
                praxis_server: {
                  type: 'sse',
                  url: 'http://127.0.0.1:8081/mcp',
                  cache_tools_list: true,
                },
              },
              agents: agentConfig.agents.map(agent => ({
                id: agent.id,
                name: agent.name,
                description: agent.description,
                defaultModel: agent.defaultModel,
                modelSettings: agent.modelSettings || {},
                systemPrompt: agent.systemPrompt,
                availableTools: agent.availableTools || [],
                handoffNames: agent.handoffNames || [],
                mcpServers: agent.mcpServers || [],
                guardrails: agent.guardrails || [],
                historyStorage: (agent.historyStorage || 'sqlite') as HistoryStorageType,
              })),
            };
            store.importAgentConfig(importConfig);
          }
        });
      }
    }
  }, []);

  // Update URL when agent mode or editing state changes
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);

    if (agentMode) {
      params.set('mode', 'agent');
      // Store the current agent configuration name if available
      const currentAgentConfig = store.agentConfig;
      if (currentAgentConfig?.default_agent_name) {
        params.set('agent', currentAgentConfig.default_agent_name);
      } else {
        params.delete('agent');
      }
    } else {
      params.delete('mode');
      params.delete('agent');
    }

    const newUrl = params.toString()
      ? `${window.location.pathname}?${params.toString()}`
      : window.location.pathname;
    window.history.replaceState({}, '', newUrl);
  }, [agentMode, store.agentConfig]);
  // --- End URL Parameter Handling --- //

  const pluginsForPanel: Plugin[] = useMemo(
    () => (agentMode ? [] : availablePlugins),
    [agentMode, availablePlugins]
  );

  const selectedNodeForPluginPanel = useMemo(
    () =>
      agentMode
        ? null
        : (nodes.find(n => n.id === selectedNodeId) as Node<PipelinePluginNodeData> | null),
    [agentMode, nodes, selectedNodeId]
  );

  const [menu, setMenu] = useState<any>(null);
  const [isImportModalOpen, setIsImportModalOpen] = useState(false);

  const isValidConnection = useCallback(
    (connection: Connection): boolean => {
      const currentFlowNodes = agentMode ? agentNodes : nodes;
      const sourceNode = currentFlowNodes.find(node => node.id === connection.source);
      const targetNode = currentFlowNodes.find(node => node.id === connection.target);
      if (!sourceNode || !targetNode || !sourceNode.data || !sourceNode.data) return false;
      if (agentMode) return sourceNode.type === 'agent' && targetNode.type === 'agent';
      const sourcePluginData = sourceNode.data as PipelinePluginNodeData;
      const targetPluginData = targetNode.data as PipelinePluginNodeData;
      const sourceHandleName = connection.sourceHandle?.replace('output-', '') || '';
      const targetHandleName = connection.targetHandle?.replace('input-', '') || '';
      const sourceOutput = sourcePluginData.outputTypes?.find(
        output => output.name === sourceHandleName
      );
      const targetInput = targetPluginData.inputTypes?.find(
        input => input.name === targetHandleName
      );
      if (!sourceOutput || !targetInput) return false;
      return canConnectTypes(sourceOutput, targetInput) || sourceOutput.name === targetInput.name;
    },
    [agentMode, nodes, agentNodes]
  );

  const onDragOver = useCallback((event: React.DragEvent) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = 'move';
  }, []);

  const onDrop = useCallback(
    (event: React.DragEvent) => {
      event.preventDefault();
      if (!reactFlowWrapper.current) return;
      const itemDataString = event.dataTransfer.getData('application/reactflow');
      if (!itemDataString) return;
      const itemData = JSON.parse(itemDataString);
      const position = project({
        x: event.clientX - reactFlowWrapper.current.getBoundingClientRect().left,
        y: event.clientY - reactFlowWrapper.current.getBoundingClientRect().top,
      });

      if (agentMode) {
        storeAddAgent(itemData as Agent, position);
      } else {
        const plugin = itemData as Plugin;
        if (plugin.type === NodeType.Source) position.x = 50;
        const newPipelineNodeId = storeAddPipelineNode(plugin, position);
        if (isSmartBuilderActive && selectedNodeId && newPipelineNodeId) {
          const sourceNode = nodes.find(n => n.id === selectedNodeId);
          const targetNode = nodes.find(n => n.id === newPipelineNodeId);
          if (sourceNode && targetNode && sourceNode.data && targetNode.data) {
            const sourcePd = sourceNode.data as PipelinePluginNodeData;
            const targetPd = targetNode.data as PipelinePluginNodeData;
            if (sourcePd.outputTypes && targetPd.inputTypes) {
              for (const output of sourcePd.outputTypes) {
                for (const input of targetPd.inputTypes) {
                  if (canConnectTypes(output, input)) {
                    if (sourceNode.id && targetNode.id && output.name && input.name) {
                      const newEdge: Edge = {
                        id: `edge-${sourceNode.id}-${targetNode.id}-${output.name}-${input.name}-${Date.now()}`,
                        source: sourceNode.id,
                        target: targetNode.id,
                        sourceHandle: `output-${output.name}`,
                        targetHandle: `input-${input.name}`,
                        type: defaultEdgeOptions.type,
                        animated: defaultEdgeOptions.animated,
                        style: pipelineEdgeStyle,
                        markerEnd: pipelineMarkerEnd,
                        label: output.name,
                      };
                      storeAddConnection(newEdge);
                      setTimeout(() => fitView({ padding: 0.2 }), 50);
                      return;
                    }
                  }
                }
              }
            }
          }
        }
      }
      setTimeout(() => fitView({ padding: 0.2 }), 50);
    },
    [
      agentMode,
      project,
      storeAddAgent,
      storeAddPipelineNode,
      isSmartBuilderActive,
      selectedNodeId,
      nodes,
      storeAddConnection,
      fitView,
      isValidConnection,
    ]
  );

  const handleReactFlowConnect = useCallback(
    (params: Connection) => {
      if (params.source && params.target) {
        // Check if this is an agent-to-agent connection for bidirectional handling
        const sourceNode = (agentMode ? agentNodes : nodes).find(n => n.id === params.source);
        const targetNode = (agentMode ? agentNodes : nodes).find(n => n.id === params.target);

        const isAgentConnection =
          agentMode && sourceNode?.type === 'agent' && targetNode?.type === 'agent';

        const newEdge: Edge = {
          ...params,
          id: `edge-${params.source}-${params.target}-${params.sourceHandle || 'source'}-${params.targetHandle || 'target'}-${Date.now()}`,
          type: defaultEdgeOptions.type,
          animated: defaultEdgeOptions.animated,
          label: isAgentConnection ? '⟷' : params.sourceHandle?.replace('output-', '') || undefined,
          source: params.source,
          target: params.target,
          sourceHandle: params.sourceHandle || undefined,
          targetHandle: params.targetHandle || undefined,
          className: isAgentConnection ? 'bidirectional' : undefined,
          style: isAgentConnection ? agentEdgeStyle : pipelineEdgeStyle,
          markerEnd: isAgentConnection ? agentMarkerEnd : pipelineMarkerEnd,
          ...(isAgentConnection && {
            markerStart: agentMarkerStart,
          }),
        };
        storeAddConnection(newEdge);
      }
    },
    [storeAddConnection, agentMode, agentNodes, nodes]
  );

  const handleExport = useCallback(() => {
    let yamlOutput = '';
    let filename = 'config.yaml';
    const currentStoreState = useWorkflowStore.getState();
    if (currentStoreState.agentMode) {
      if (currentStoreState.agentConfig) {
        yamlOutput = currentStoreState.exportAgentConfig();
        filename = `${currentStoreState.agentConfig.default_agent_name.replace(/\s+/g, '_') || 'agent_config'}.yaml`;
      } else {
        alert('No agent configuration to export.');
        return;
      }
    } else {
      if (currentStoreState.nodes.length === 0) {
        alert('Workflow is empty.');
        return;
      }
      yamlOutput = convertReactFlowToYaml({
        nodes: currentStoreState.nodes as Node<PipelinePluginNodeData>[],
        edges: currentStoreState.edges,
        id: currentStoreState.workflowId,
        name: currentStoreState.workflowName,
        description: currentStoreState.workflowDescription,
      });
      filename = `${currentStoreState.workflowName?.replace(/\s+/g, '_') || 'pipeline_workflow'}.yaml`;
    }
    saveYamlFile(yamlOutput, filename);
  }, []);

  const handleClear = useCallback(() => {
    if (
      window.confirm(
        'Are you sure you want to clear the current view? This action cannot be undone.'
      )
    ) {
      storeClearWorkflow();
      fitView();
    }
  }, [storeClearWorkflow, fitView]);

  const onNodeContextMenu = useCallback(
    (event: React.MouseEvent, node: Node) => {
      event.preventDefault();
      setMenu({ id: node.id, top: event.clientY, left: event.clientX, type: 'node' });
    },
    [setMenu]
  );
  const onEdgeContextMenu = useCallback(
    (event: React.MouseEvent, edge: Edge) => {
      event.preventDefault();
      setMenu({ id: edge.id, top: event.clientY, left: event.clientX, type: 'edge' });
    },
    [setMenu]
  );

  const onNodeDoubleClick = useCallback(
    async (event: React.MouseEvent, node: Node) => {
      // Check if this is an agent node (either in Agent Mode or Pipeline Mode)
      const isAgentNode = node.type === 'agent' || (node.data as any)?.type === NodeType.Agent;

      if (isAgentNode) {
        console.log('[App.onNodeDoubleClick] Agent node double-clicked:', {
          nodeId: node.id,
          nodeType: node.type,
          dataType: (node.data as any)?.type,
          agentName: (node.data as any)?.name,
        });

        // If we're not in agent mode, switch to it first
        if (!agentMode) {
          setAgentMode(true);
        }

        // Check if we already have agent configuration loaded for this agent
        const currentState = useWorkflowStore.getState();
        const agentPlugin = node.data as Plugin;

        console.log('[App.onNodeDoubleClick] Current state check:', {
          agentNodesCount: currentState.agentNodes.length,
          agentOverridesCount: Object.keys(currentState.agentOverrides).length,
          hasAgentConfig: !!currentState.agentConfig,
        });

        // If we already have agents loaded and this agent is among them, don't re-fetch
        const existingAgent = currentState.agentNodes.find(
          agentNode => agentNode.data.agent.name === agentPlugin.name
        );

        if (existingAgent && currentState.agentConfig) {
          console.log('[App.onNodeDoubleClick] Agent already loaded, skipping fetch');
          // We already have this agent loaded, just fit the view
          setTimeout(() => {
            fitView({ padding: 0.2, duration: 800 });
          }, 100);
          return;
        }

        console.log('[App.onNodeDoubleClick] Fetching agent configuration from backend');
        // Only fetch from backend if we don't have the agent configuration loaded
        const agentConfig = await fetchFullAgentConfiguration(agentPlugin.name);

        if (agentConfig) {
          // Convert to AgentConfig format and import it
          const importConfig = {
            default_agent_name: agentConfig.defaultAgentName,
            history_storage: 'sqlite' as const,
            mcp_servers: {
              praxis_server: {
                type: 'sse',
                url: 'http://127.0.0.1:8081/mcp',
                cache_tools_list: true,
              },
            },
            agents: agentConfig.agents.map(agent => ({
              id: agent.id,
              name: agent.name,
              description: agent.description,
              defaultModel: agent.defaultModel,
              modelSettings: agent.modelSettings || {},
              systemPrompt: agent.systemPrompt,
              availableTools: agent.availableTools || [],
              handoffNames: agent.handoffNames || [],
              mcpServers: agent.mcpServers || [],
              guardrails: agent.guardrails || [],
              historyStorage: (agent.historyStorage || 'sqlite') as HistoryStorageType,
            })),
          };

          // Import the agent configuration
          store.importAgentConfig(importConfig);

          // Fit view to show all agents
          setTimeout(() => {
            fitView({ padding: 0.2, duration: 800 });
          }, 100);
        }
      }
    },
    [agentMode, setAgentMode, store, fitView]
  );

  return (
    <div className="flex flex-col w-screen h-screen">
      <div className="z-10 flex items-center justify-between p-3 text-white bg-gray-800 shadow-md">
        <h1 className="text-xl font-semibold">Workflow Workbench</h1>
        <div className="mode-toggle">
          <button
            className={`toggle-btn ${!agentMode ? 'active' : ''}`}
            onClick={() => {
              setAgentMode(false);
              // Just switch mode, no need to close anything
            }}
          >
            Pipeline Mode
          </button>
          <button
            className={`toggle-btn ${agentMode ? 'active' : ''}`}
            onClick={() => setAgentMode(true)}
          >
            Agent Mode (BETA)
          </button>
        </div>
        <div className="flex items-center space-x-2">
          <label htmlFor="smart-builder-toggle" className="flex items-center cursor-pointer">
            <span className="mr-2 text-sm">Smart Builder:</span>
            <div className="relative">
              <input
                type="checkbox"
                id="smart-builder-toggle"
                className="sr-only"
                checked={isSmartBuilderActive}
                onChange={toggleSmartBuilder}
              />
              <div
                className={`block w-10 h-6 rounded-full transition-colors ${isSmartBuilderActive ? 'bg-blue-500' : 'bg-gray-600'}`}
              ></div>
              <div
                className={`dot absolute left-1 top-1 bg-white w-4 h-4 rounded-full transition-transform ${isSmartBuilderActive ? 'transform translate-x-full' : ''}`}
              ></div>
            </div>
          </label>
          <button
            onClick={() => setIsImportModalOpen(true)}
            className="px-3 py-1.5 text-sm bg-blue-500 hover:bg-blue-600 rounded-md"
          >
            Import YAML
          </button>
          <button
            onClick={handleExport}
            className="px-3 py-1.5 text-sm bg-green-500 hover:bg-green-600 rounded-md"
          >
            Export YAML
          </button>
          <button
            onClick={handleClear}
            className="px-3 py-1.5 text-sm bg-red-500 hover:bg-red-600 rounded-md"
          >
            Clear All
          </button>
        </div>
      </div>

      <div className="flex flex-1 overflow-hidden">
        {agentMode ? (
          <AgentToolbox
            selectedAgentId={selectedAgentId}
            availablePlugins={availablePlugins}
            isLoading={isLoadingPlugins}
            error={pluginFetchError}
          />
        ) : (
          <PluginPanel
            plugins={pluginsForPanel}
            isSmartBuilderActive={isSmartBuilderActive}
            selectedNode={selectedNodeForPluginPanel}
            isLoading={isLoadingPlugins}
            error={pluginFetchError}
          />
        )}
        <div className="flex-1 h-full" ref={reactFlowWrapper}>
          <ReactFlow
            nodes={agentMode ? agentNodes : nodes}
            edges={agentMode ? agentEdges : edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={handleReactFlowConnect}
            onDragOver={onDragOver}
            onDrop={onDrop}
            nodeTypes={nodeTypes}
            defaultEdgeOptions={defaultEdgeOptions}
            connectionLineType={ConnectionLineType.SmoothStep}
            isValidConnection={isValidConnection}
            fitView
            deleteKeyCode={['Backspace', 'Delete']}
            onNodeContextMenu={onNodeContextMenu}
            onEdgeContextMenu={onEdgeContextMenu}
            onPaneClick={() => setMenu(null)}
            onNodeDoubleClick={onNodeDoubleClick}
          >
            <Background />
            <Controls />
            <MiniMap />
            <Panel position="top-right">
              <div className="p-2 text-xs text-white bg-gray-700 rounded-bl-md">
                Mode: {agentMode ? 'Agent Builder' : 'Pipeline Builder'} / Name:{' '}
                {agentMode
                  ? useWorkflowStore.getState().agentConfig?.default_agent_name || 'Untitled Agents'
                  : workflowName || 'Untitled Pipeline'}
              </div>
            </Panel>
          </ReactFlow>
        </div>
      </div>

      {isImportModalOpen && (
        <ImportModal
          isOpen={isImportModalOpen}
          onClose={() => setIsImportModalOpen(false)}
          availablePlugins={availablePlugins}
        />
      )}

      {configNodeId && !agentMode && (
        <ConfigurationModal
          isOpen={!!configNodeId}
          onClose={() => storeSetConfigNodeId(null)}
          plugin={nodes.find(n => n.id === configNodeId)?.data as PipelinePluginNodeData | null}
          onSave={storeUpdateNodeConfiguration}
          nodeId={configNodeId}
          onEditAgent={
            nodes.find(n => n.id === configNodeId)?.data?.type === NodeType.Agent
              ? async () => {
                  const plugin = nodes.find(n => n.id === configNodeId)?.data;
                  if (plugin) {
                    // Switch to agent mode
                    setAgentMode(true);

                    // Check if we already have agent configuration loaded for this agent
                    const currentState = useWorkflowStore.getState();

                    // If we already have agents loaded and this agent is among them, don't re-fetch
                    const existingAgent = currentState.agentNodes.find(
                      agentNode => agentNode.data.agent.name === plugin.name
                    );

                    if (existingAgent && currentState.agentConfig) {
                      // We already have this agent loaded, just close the modal
                      storeSetConfigNodeId(null);
                      return;
                    }

                    // Only fetch from backend if we don't have the agent configuration loaded
                    const agentConfig = await fetchFullAgentConfiguration(plugin.name);

                    if (agentConfig) {
                      // Convert to AgentConfig format and import it
                      const importConfig = {
                        default_agent_name: agentConfig.defaultAgentName,
                        history_storage: 'sqlite' as const,
                        mcp_servers: {
                          praxis_server: {
                            type: 'sse',
                            url: 'http://127.0.0.1:8081/mcp',
                            cache_tools_list: true,
                          },
                        },
                        agents: agentConfig.agents.map(agent => ({
                          id: agent.id,
                          name: agent.name,
                          description: agent.description,
                          defaultModel: agent.defaultModel,
                          modelSettings: agent.modelSettings || {},
                          systemPrompt: agent.systemPrompt,
                          availableTools: agent.availableTools || [],
                          handoffNames: agent.handoffNames || [],
                          mcpServers: agent.mcpServers || [],
                          guardrails: agent.guardrails || [],
                          historyStorage: (agent.historyStorage || 'sqlite') as HistoryStorageType,
                        })),
                      };

                      // Import the agent configuration
                      store.importAgentConfig(importConfig);
                    }
                    storeSetConfigNodeId(null);
                  }
                }
              : undefined
          }
        />
      )}
      {configNodeId && agentMode && (
        <AgentConfigModal
          isOpen={!!configNodeId}
          onClose={() => storeSetConfigNodeId(null)}
          agentNodeId={configNodeId}
          availablePlugins={availablePlugins}
        />
      )}
      {menu && (
        <ContextMenu
          id={menu.id}
          top={menu.top}
          left={menu.left}
          type={menu.type}
          onClose={() => setMenu(null)}
        />
      )}
    </div>
  );
}

function App() {
  // --- State for Plugin Data --- //
  const [availablePlugins, setAvailablePlugins] = useState<Plugin[]>([]);
  const [isLoadingPlugins, setIsLoadingPlugins] = useState<boolean>(true);
  const [pluginFetchError, setPluginFetchError] = useState<string | null>(null);

  // --- Fetch Plugin Data --- //
  useEffect(() => {
    const loadPlugins = async () => {
      setIsLoadingPlugins(true);
      setPluginFetchError(null);

      try {
        const plugins = await fetchAllFromGraphQL();
        console.log(
          '[App] Successfully fetched plugins and pipelines from GraphQL:',
          plugins.length
        );
        setAvailablePlugins(plugins);

        // Validate and clean edges after plugins are loaded
        setTimeout(() => {
          useWorkflowStore.getState().validateAndCleanEdges();
        }, 100);
      } catch (error) {
        console.error('[App] Error fetching plugins from GraphQL:', error);
        setPluginFetchError(
          `Error fetching plugins: ${error instanceof Error ? error.message : String(error)}`
        );
        setAvailablePlugins([]); // Set empty array on error
      } finally {
        setIsLoadingPlugins(false);
      }
    };

    loadPlugins();
  }, []);
  // --- End Fetch Plugin Data --- //

  return (
    <ReactFlowProvider>
      <PluginsContext.Provider
        value={{
          plugins: availablePlugins,
          isLoading: isLoadingPlugins,
          error: pluginFetchError,
        }}
      >
        <WorkflowBuilder />
      </PluginsContext.Provider>
    </ReactFlowProvider>
  );
}

export default App;

const ContextMenu: React.FC<any> = ({ id, top, left, type, onClose }) => {
  const { removeNode, onEdgesChange: storeOnEdgesChange } = useWorkflowStore(state => ({
    removeNode: state.removeNode,
    onEdgesChange: state.onEdgesChange,
  }));
  const handleDelete = () => {
    if (type === 'node') removeNode(id);
    else if (type === 'edge') storeOnEdgesChange([{ type: 'remove', id }]);
    onClose();
  };
  return (
    <div
      style={{ top, left, position: 'absolute', zIndex: 1000 }}
      className="p-2 text-sm bg-white rounded-md shadow-lg"
    >
      <button
        onClick={handleDelete}
        className="block w-full px-2 py-1 text-left rounded hover:bg-gray-100"
      >
        Delete {type}
      </button>
    </div>
  );
};
