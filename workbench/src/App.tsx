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
  // Remove unused specific types
  // NodeSelectionChange,
  // NodePositionChange,
  // NodeDimensionChange,
  // NodeRemoveChange,
} from 'reactflow';
import 'reactflow/dist/style.css';

import { PluginNode } from './components/PluginNode';
import { PluginPanel } from './components/PluginPanel';
import { ImportModal } from './components/ImportModal';
import { ConfigurationModal } from './components/ConfigurationModal';
import { Plugin, NodeType, NODE_COLORS, ConnectionStatus } from './types';
import { useWorkflowStore } from './store/workflowStore';
import { convertReactFlowToYaml } from './utils/workflowConverter';
import { saveYamlFile } from './utils/fileUtils';
import { canConnectTypes } from './utils/compatibilityUtils';
import { fetchPluginsFromGraphQL } from './utils/pluginFetcher';
import { hardcodedPluginData } from './data/hardcodedPlugins';

// Define node types for the flow
const nodeTypes = {
  plugin: PluginNode,
};

// Set default edge options
const defaultEdgeOptions: DefaultEdgeOptions = {
  type: 'smoothstep',
  animated: true,
  style: {
    strokeWidth: 2,
  },
  labelShowBg: true,
  labelBgPadding: [4, 2] as [number, number],
  labelBgBorderRadius: 4,
  labelBgStyle: { fill: 'rgba(255, 255, 255, 0.8)', fillOpacity: 0.8 },
  labelStyle: { fill: '#333', fontSize: 10 },
};

// Control whether to fetch from GraphQL or use hardcoded data
// Read from Vite environment variable, default to true if not set or invalid
const USE_GRAPHQL_DATA = import.meta.env.VITE_USE_GRAPHQL_DATA
  ? import.meta.env.VITE_USE_GRAPHQL_DATA.toLowerCase() === 'true'
  : true;

function WorkflowBuilder() {
  const { project, fitView } = useReactFlow();
  const reactFlowWrapper = useRef<HTMLDivElement>(null);
  const {
    nodes,
    edges,
    selectedNodeId,
    configNodeId,
    isSmartBuilderActive,
    onNodesChange,
    onEdgesChange,
    addNode,
    addConnection,
    clearWorkflow,
    toggleSmartBuilder,
    setConfigNodeId,
    updateNodeConfiguration,
    getNodeConfiguration,
  } = useWorkflowStore(state => ({
    nodes: state.nodes,
    edges: state.edges,
    selectedNodeId: state.selectedNodeId,
    configNodeId: state.configNodeId,
    isSmartBuilderActive: state.isSmartBuilderActive,
    onNodesChange: state.onNodesChange,
    onEdgesChange: state.onEdgesChange,
    addNode: state.addNode,
    addConnection: state.addConnection,
    clearWorkflow: state.clearWorkflow,
    toggleSmartBuilder: state.toggleSmartBuilder,
    setConfigNodeId: state.setConfigNodeId,
    updateNodeConfiguration: state.updateNodeConfiguration,
    getNodeConfiguration: state.getNodeConfiguration,
  }));
  const { workflowName } = useWorkflowStore(state => ({
    workflowName: state.workflowName,
  }));

  // --- State for Plugin Data --- //
  const [availablePlugins, setAvailablePlugins] = useState<Plugin[]>([]);
  const [isLoadingPlugins, setIsLoadingPlugins] = useState<boolean>(true);
  const [pluginFetchError, setPluginFetchError] = useState<string | null>(null);
  // --- End Plugin Data State --- //

  // --- Fetch Plugin Data and Import Default Workflow --- //
  useEffect(() => {
    const loadPlugins = async () => {
      setIsLoadingPlugins(true);
      setPluginFetchError(null);
      let plugins: Plugin[] = [];

      if (USE_GRAPHQL_DATA) {
        try {
          plugins = await fetchPluginsFromGraphQL();
          if (plugins.length === 0) {
            // Fallback if fetch returns empty (e.g., server error handled in fetcher)
            console.warn(
              '[WorkflowBuilder] GraphQL fetch returned no plugins, falling back to hardcoded data.'
            );
            plugins = hardcodedPluginData.plugins;
            setPluginFetchError('Failed to fetch plugins from server, using fallback data.');
          } else {
            console.log('[WorkflowBuilder] Successfully fetched plugins from GraphQL.');
          }
        } catch (error) {
          console.error('[WorkflowBuilder] Error fetching plugins from GraphQL:', error);
          plugins = hardcodedPluginData.plugins; // Fallback on error
          setPluginFetchError(
            `Error fetching plugins: ${
              error instanceof Error ? error.message : String(error)
            }. Using fallback data.`
          );
        }
      } else {
        console.log('[WorkflowBuilder] Using hardcoded plugin data.');
        plugins = hardcodedPluginData.plugins;
      }

      setAvailablePlugins(plugins);
      setIsLoadingPlugins(false);
    };

    loadPlugins();
  }, []); // Empty dependency array ensures this runs only once on mount
  // --- End Fetch Plugin Data --- //

  // --- Effect to Validate/Update Edges from LocalStorage against Current Plugins ---
  useEffect(() => {
    if (isLoadingPlugins || availablePlugins.length === 0) {
      return; // Wait until plugins are loaded
    }

    const currentStore = useWorkflowStore.getState();
    const currentNodes = currentStore.nodes;
    const currentEdges = currentStore.edges;
    const { setEdges: storeSetEdges } = useWorkflowStore.getState(); // Get setEdges action

    if (currentEdges.length === 0) {
      return; // No edges to validate
    }

    console.log('[App.tsx] Validating/Updating loaded edges against current plugins...');

    const validatedEdges: Edge[] = [];
    let edgesChanged = false;

    for (const edge of currentEdges) {
      const sourceNode = currentNodes.find(n => n.id === edge.source);
      const targetNode = currentNodes.find(n => n.id === edge.target);

      if (!sourceNode || !targetNode) {
        console.warn(
          `[Edge Validation] Skipping edge ${edge.id} due to missing source/target node.`
        );
        validatedEdges.push(edge); // Keep edge if nodes are missing for now
        continue;
      }

      const sourcePluginDef = availablePlugins.find(p => p.name === sourceNode.data.name);
      const targetPluginDef = availablePlugins.find(p => p.name === targetNode.data.name);

      if (!sourcePluginDef || !targetPluginDef) {
        console.warn(
          `[Edge Validation] Skipping edge ${edge.id} due to missing plugin definition for nodes.`
        );
        validatedEdges.push(edge); // Keep edge if definitions are missing
        continue;
      }

      let currentSourceHandle = edge.sourceHandle;
      let currentTargetHandle = edge.targetHandle;
      let edgeNeedsUpdate = false;

      const sourceHandleName = edge.sourceHandle?.replace('output-', '') || '';
      const targetHandleName = edge.targetHandle?.replace('input-', '') || '';

      const sourceOutputExists = sourcePluginDef.outputTypes.some(
        ot => ot.name === sourceHandleName
      );
      const targetInputExists = targetPluginDef.inputTypes.some(it => it.name === targetHandleName);

      if (!sourceOutputExists) {
        console.log(
          `[Edge Validation] Source handle ${edge.sourceHandle} not found on ${sourceNode.data.name}. Attempting to find alternative.`
        );
        // Attempt to find a compatible alternative for source
        const originalTargetInputType = targetPluginDef.inputTypes.find(
          it => it.name === targetHandleName
        );
        if (originalTargetInputType) {
          for (const altOutput of sourcePluginDef.outputTypes) {
            if (canConnectTypes(altOutput, originalTargetInputType)) {
              console.log(
                `[Edge Validation] Found compatible alternative source handle: output-${altOutput.name} for ${edge.id}`
              );
              currentSourceHandle = `output-${altOutput.name}`;
              edgeNeedsUpdate = true;
              break;
            }
          }
        }
      }

      if (!targetInputExists && !edgeNeedsUpdate) {
        // If already updated source, target might now be compatible or needs re-check
        const currentSourceOutputName = currentSourceHandle?.replace('output-', '') || '';
        const currentSourceOutputType = sourcePluginDef.outputTypes.find(
          ot => ot.name === currentSourceOutputName
        );
        if (currentSourceOutputType) {
          console.log(
            `[Edge Validation] Target handle ${edge.targetHandle} not found on ${targetNode.data.name}. Attempting to find alternative.`
          );
          for (const altInput of targetPluginDef.inputTypes) {
            if (canConnectTypes(currentSourceOutputType, altInput)) {
              console.log(
                `[Edge Validation] Found compatible alternative target handle: input-${altInput.name} for ${edge.id}`
              );
              currentTargetHandle = `input-${altInput.name}`;
              edgeNeedsUpdate = true;
              break;
            }
          }
        }
      } else if (edgeNeedsUpdate && targetInputExists) {
        // If source was updated, re-check if original target is still the best fit
        const updatedSourceOutputName = currentSourceHandle?.replace('output-', '') || '';
        const updatedSourceOutputType = sourcePluginDef.outputTypes.find(
          ot => ot.name === updatedSourceOutputName
        );
        const originalTargetInputType = targetPluginDef.inputTypes.find(
          it => it.name === targetHandleName
        );
        if (
          updatedSourceOutputType &&
          originalTargetInputType &&
          !canConnectTypes(updatedSourceOutputType, originalTargetInputType)
        ) {
          // Original target is no longer compatible with new source, find new target
          console.log(
            `[Edge Validation] Original target ${edge.targetHandle} no longer compatible with new source. Finding new target.`
          );
          edgeNeedsUpdate = false; // Reset and find new one
          for (const altInput of targetPluginDef.inputTypes) {
            if (canConnectTypes(updatedSourceOutputType, altInput)) {
              console.log(
                `[Edge Validation] Found compatible alternative target handle: input-${altInput.name} for ${edge.id}`
              );
              currentTargetHandle = `input-${altInput.name}`;
              edgeNeedsUpdate = true;
              break;
            }
          }
        }
      }

      if (edgeNeedsUpdate) {
        // Final check if the new pair is actually valid before pushing the change
        const finalSourceOutput = sourcePluginDef.outputTypes.find(
          ot => ot.name === (currentSourceHandle?.replace('output-', '') || '')
        );
        const finalTargetInput = targetPluginDef.inputTypes.find(
          it => it.name === (currentTargetHandle?.replace('input-', '') || '')
        );

        if (
          finalSourceOutput &&
          finalTargetInput &&
          canConnectTypes(finalSourceOutput, finalTargetInput)
        ) {
          validatedEdges.push({
            ...edge,
            sourceHandle: currentSourceHandle,
            targetHandle: currentTargetHandle,
          });
          edgesChanged = true;
          console.log(
            `[Edge Validation] Updated edge ${edge.id}: SH=${currentSourceHandle}, TH=${currentTargetHandle}`
          );
        } else {
          console.warn(
            `[Edge Validation] Could not find valid compatible handles for edge ${edge.id} after attempting update. Keeping original.`
          );
          validatedEdges.push(edge); // Keep original if update fails validation
        }
      } else {
        validatedEdges.push(edge); // Keep original if no update was attempted or needed
      }
    }

    if (edgesChanged) {
      console.log('[App.tsx] Applying validated/updated edges to the store.');
      storeSetEdges(validatedEdges);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [availablePlugins, isLoadingPlugins, nodes.length]); // Rerun if plugins or nodes change (nodes.length to catch initial load)
  // Note: `nodes` from useWorkflowStore is a dependency to ensure this runs after nodes are also loaded.
  // `setEdges` from the store is stable and doesn't need to be a dependency.

  const [connectionStatus, setConnectionStatus] = useState<ConnectionStatus>(
    ConnectionStatus.Valid
  );

  // --- Process Edges for Selection Styling --- //
  const processedEdges = useMemo(() => {
    return edges.map(edge => {
      if (edge.selected) {
        return {
          ...edge,
          style: {
            ...edge.style, // Keep original style (like color from onConnect)
            strokeWidth: parseFloat(String(edge.style?.strokeWidth ?? 2)) + 1.5,
            stroke: '#3b82f6', // Apply a distinct blue selection color
          },
          // zIndex: 1000, // Optional: Bring selected edges to the front
        };
      }
      return edge; // Return original edge if not selected
    });
  }, [edges]);
  // --- End Edge Processing --- //

  // --- Context Menu State --- //
  const [menu, setMenu] = useState<{
    id: string;
    top: number;
    left: number;
    type: 'node' | 'edge';
  } | null>(null);
  // --- End Context Menu State --- //

  // --- Import Modal State --- //
  const [isImportModalOpen, setIsImportModalOpen] = useState(false);
  // --- End Import Modal State --- //

  const isValidConnection = useCallback((connection: Connection): boolean => {
    const currentNodes = useWorkflowStore.getState().nodes;
    const sourceNode = currentNodes.find(node => node.id === connection.source);
    const targetNode = currentNodes.find(node => node.id === connection.target);

    if (!sourceNode || !targetNode || !sourceNode.data || !targetNode.data) return false;

    const sourceHandle = connection.sourceHandle?.replace('output-', '') || '';
    const targetHandle = connection.targetHandle?.replace('input-', '') || '';

    const sourceOutput = sourceNode.data.outputTypes.find(output => output.name === sourceHandle);
    const targetInput = targetNode.data.inputTypes.find(input => input.name === targetHandle);

    if (!sourceOutput || !targetInput) return false;

    // Check for type compatibility first
    if (canConnectTypes(sourceOutput, targetInput)) {
      return true;
    }

    // Allow connections when input and output have the same name, even if types differ
    // This handles legacy plugins with mismatched type definitions
    if (sourceOutput.name === targetInput.name) {
      console.log(
        `Allowing connection with matching names "${sourceOutput.name}" despite type mismatch`
      );
      return true;
    }

    return false;
  }, []);

  const onDragOver = useCallback((event: React.DragEvent) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = 'move';
  }, []);

  const onDrop = useCallback(
    (event: React.DragEvent) => {
      event.preventDefault();

      if (!reactFlowWrapper.current) return;

      const reactFlowBounds = reactFlowWrapper.current.getBoundingClientRect();
      const plugin: Plugin = JSON.parse(event.dataTransfer.getData('application/reactflow'));

      const position = project({
        x: event.clientX - reactFlowBounds.left,
        y: event.clientY - reactFlowBounds.top,
      });

      if (plugin.type === NodeType.Source) {
        position.x = 50;
      }

      // --- Create the new node ---
      const newNodeId = `${plugin.type}-${plugin.name}-${Date.now()}`;
      addNode(plugin, position);
      // Acknowledging the limitation: We assume the node added uses an ID similar enough to newNodeId
      // or is the last node added. A better `addNode` return value is needed for robustness.

      // --- Smart Builder Auto-Connect (Requires previous node) ---
      const currentStoreState = useWorkflowStore.getState();
      const activeSmartBuilder = currentStoreState.isSmartBuilderActive;
      const previouslySelectedNodeId = currentStoreState.selectedNodeId;
      const currentNodes = currentStoreState.nodes;

      const actualTargetNode =
        currentNodes.find(n => n.id === newNodeId) ?? currentNodes[currentNodes.length - 1];

      // --- Smart Builder Auto-Connect (Requires previous node) ---
      if (activeSmartBuilder && previouslySelectedNodeId && actualTargetNode) {
        const sourceNode = currentNodes.find(n => n.id === previouslySelectedNodeId);
        // Ensure source and target are valid and different before trying to connect
        if (sourceNode && sourceNode.id !== actualTargetNode.id) {
          let connectionMade = false;
          for (const output of sourceNode.data.outputTypes) {
            for (const input of actualTargetNode.data.inputTypes) {
              if (canConnectTypes(output, input)) {
                const sourceHandle = `output-${output.name}`;
                const targetHandle = `input-${input.name}`;
                const connectionParams: Connection = {
                  source: sourceNode.id,
                  target: actualTargetNode.id,
                  sourceHandle,
                  targetHandle,
                };

                if (isValidConnection(connectionParams)) {
                  const newEdge: Edge = {
                    id: `${sourceNode.id}-${sourceHandle}-${actualTargetNode.id}-${targetHandle}-${Date.now()}`,
                    source: sourceNode.id,
                    target: actualTargetNode.id,
                    sourceHandle,
                    targetHandle,
                    type: 'smoothstep',
                    animated: true,
                    label: output.name,
                    style: {
                      strokeWidth: 2,
                      stroke: NODE_COLORS[sourceNode.data.type as NodeType] || '#888',
                    },
                  };
                  console.log('[Smart Builder] Auto-connecting:', newEdge);
                  addConnection(newEdge);
                  connectionMade = true;
                  break;
                }
              }
            }
            if (connectionMade) break;
          }
        }
      }
      // --- End Smart Builder Auto-Connect ---

      // --- Smart Builder Auto-Select (Runs if SB is active and node exists) ---
      if (activeSmartBuilder && actualTargetNode) {
        const changes: NodeChange[] = [];
        // Deselect previous node ONLY if it's different from the new node
        if (previouslySelectedNodeId && previouslySelectedNodeId !== actualTargetNode.id) {
          changes.push({
            type: 'select',
            id: previouslySelectedNodeId,
            selected: false,
          });
        }
        // Select the new node (even if it's the same as the previous one, ensures it's selected)
        changes.push({
          type: 'select',
          id: actualTargetNode.id,
          selected: true,
        });

        console.log('[Smart Builder] Applying selection changes:', changes);
        if (changes.length > 0) {
          onNodesChange(changes);
        }
      }
      // --- End Smart Builder Auto-Select ---

      // Fit view after node is potentially connected and selected
      setTimeout(() => {
        fitView({ padding: 0.2 });
      }, 50);
    },
    [
      project,
      fitView,
      addNode, // Need addNode from store
      addConnection, // Need addConnection from store
      onNodesChange, // Need onNodesChange from store
      isValidConnection, // Need isValidConnection callback
      // isSmartBuilderActive, selectedNodeId, nodes are accessed via getState() inside
    ]
  );

  const onConnectStart = useCallback(() => {
    setConnectionStatus(ConnectionStatus.Dragging);
  }, []);

  const onConnectEnd = useCallback(() => {
    setConnectionStatus(ConnectionStatus.Valid);
  }, []);

  const onConnect = useCallback(
    (params: Connection) => {
      if (!isValidConnection(params)) {
        setConnectionStatus(ConnectionStatus.Invalid);
        setTimeout(() => setConnectionStatus(ConnectionStatus.Valid), 1000);

        // More informative error message
        const sourceHandle = params.sourceHandle?.replace('output-', '') || '';
        const targetHandle = params.targetHandle?.replace('input-', '') || '';
        console.warn(
          `Invalid connection: "${sourceHandle}" to "${targetHandle}" - type mismatch and names don't match`
        );
        return;
      }

      if (!params.source || !params.target) return;

      const currentNodes = useWorkflowStore.getState().nodes;
      const sourceNode = currentNodes.find(node => node.id === params.source);
      const sourceType = sourceNode?.data.type || 'default';
      const sourceHandleName = params.sourceHandle?.replace('output-', '') || '';

      const newConnection: Edge = {
        id: `${params.source}-${params.sourceHandle}-${params.target}-${params.targetHandle}-${Date.now()}`,
        source: params.source,
        target: params.target,
        sourceHandle: params.sourceHandle,
        targetHandle: params.targetHandle,
        type: 'smoothstep',
        animated: true,
        label: sourceHandleName, // Use the cleaned handle name for the label
        style: {
          strokeWidth: 2,
          stroke: NODE_COLORS[sourceType as NodeType] || '#888',
        },
      };

      addConnection(newConnection);
    },
    [addConnection, isValidConnection] // Dependencies for onConnect
  );

  // --- Context Menu Handlers --- //
  const onNodeContextMenu = useCallback(
    (event: React.MouseEvent, node: Node) => {
      event.preventDefault();
      const pane = reactFlowWrapper.current?.getBoundingClientRect();
      if (!pane) return;
      setMenu({
        id: node.id,
        top: event.clientY - pane.top,
        left: event.clientX - pane.left,
        type: 'node',
      });
    },
    [setMenu]
  );

  const onEdgeContextMenu = useCallback(
    (event: React.MouseEvent, edge: Edge) => {
      event.preventDefault();
      const pane = reactFlowWrapper.current?.getBoundingClientRect();
      if (!pane) return;
      setMenu({
        id: edge.id,
        top: event.clientY - pane.top,
        left: event.clientX - pane.left,
        type: 'edge',
      });
    },
    [setMenu]
  );

  const onPaneClick = useCallback(() => setMenu(null), [setMenu]);
  // --- End Context Menu Handlers --- //

  // --- Export Handler --- //
  const handleExport = useCallback(() => {
    const currentNodes = useWorkflowStore.getState().nodes;
    const currentEdges = useWorkflowStore.getState().edges;
    if (currentNodes.length === 0) {
      alert('Cannot export an empty workflow.'); // Or use a more sophisticated notification
      return;
    }
    try {
      const yamlString = convertReactFlowToYaml(currentNodes, currentEdges);
      const filename = `${workflowName || 'workflow'}.yaml`;
      saveYamlFile(yamlString, filename);
    } catch (error) {
      console.error('Export failed:', error);
      alert(`Export failed: ${error instanceof Error ? error.message : String(error)}`);
    }
  }, [workflowName]); // Dependency on workflowName for filename
  // --- End Export Handler --- //

  const handleClearWorkflow = useCallback(() => {
    if (nodes.length === 0 && edges.length === 0) {
      alert('Workflow is already empty.');
      return;
    }
    if (
      window.confirm(
        'Are you sure you want to clear the entire workflow? This action cannot be undone.'
      )
    ) {
      clearWorkflow();
      console.log('Workflow cleared by user.');
    }
  }, [nodes.length, edges.length, clearWorkflow]);

  const getConnectionLineStyle = () => {
    switch (connectionStatus) {
      case ConnectionStatus.Valid:
        return { stroke: '#4CAF50' };
      case ConnectionStatus.Invalid:
        return { stroke: '#F44336' };
      case ConnectionStatus.Dragging:
        return { stroke: '#2196F3', strokeDasharray: '5,5' };
      default:
        return { stroke: '#888' };
    }
  };

  return (
    <div className="flex h-screen bg-slate-50">
      <PluginPanel
        plugins={availablePlugins}
        isSmartBuilderActive={isSmartBuilderActive}
        selectedNode={nodes.find(node => node.id === selectedNodeId)}
        isLoading={isLoadingPlugins}
        error={pluginFetchError}
      />
      <div ref={reactFlowWrapper} className="flex-1" style={{ height: '100vh' }}>
        <ReactFlow
          nodes={nodes}
          edges={processedEdges}
          nodeTypes={nodeTypes}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          defaultEdgeOptions={defaultEdgeOptions}
          connectionLineType={ConnectionLineType.SmoothStep}
          connectionLineStyle={getConnectionLineStyle()}
          onConnectStart={onConnectStart}
          onConnectEnd={onConnectEnd}
          onDragOver={onDragOver}
          onDrop={onDrop}
          onConnect={onConnect}
          onNodeContextMenu={onNodeContextMenu}
          onEdgeContextMenu={onEdgeContextMenu}
          onPaneClick={onPaneClick}
          fitView
          minZoom={0.2}
          maxZoom={1.5}
          selectionKeyCode="Shift"
          multiSelectionKeyCode="Control"
          snapToGrid={true}
          snapGrid={[12, 12]}
          selectNodesOnDrag={false}
        >
          <Background color="#aaa" gap={12} size={1} />
          <Controls showInteractive={false} />
          <MiniMap
            nodeColor={node => {
              const nodeType = node.data?.type as NodeType;
              return NODE_COLORS[nodeType] || '#d9d9d9';
            }}
            style={{ height: 120 }}
            zoomable
            pannable
          />

          <Panel position="top-left" className="p-3 m-4 bg-white rounded shadow">
            <h3 className="font-semibold text-gray-700 text-md">Workflow Workbench</h3>
            <div className="mt-1 text-xs text-gray-500">
              Drag plugins from the sidebar to build your workflow
            </div>
            {/* Smart Builder Toggle */}
            <div className="flex items-center mt-4 mb-2">
              <input
                type="checkbox"
                id="smart-builder-toggle"
                checked={isSmartBuilderActive}
                onChange={toggleSmartBuilder}
                className="w-4 h-4 text-indigo-600 border-gray-300 rounded focus:ring-indigo-500"
              />
              <label
                htmlFor="smart-builder-toggle"
                className="block ml-2 text-sm font-medium text-gray-900"
              >
                Smart Builder
              </label>
            </div>
            {/* End Smart Builder Toggle */}
            {/* Action Buttons Panel */}
            <div className="flex flex-col mt-4 space-y-2">
              <button
                onClick={() => setIsImportModalOpen(true)}
                className="inline-flex justify-center w-full px-4 py-2 text-sm font-medium text-white bg-indigo-600 border border-transparent rounded-md shadow-sm hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500"
              >
                Import Workflow
              </button>
              {edges.length > 0 && (
                <button
                  onClick={handleExport}
                  className="inline-flex justify-center w-full px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md shadow-sm hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-gray-500"
                >
                  Export Workflow (YAML)
                </button>
              )}
              {(nodes.length > 0 || edges.length > 0) && (
                <button
                  onClick={handleClearWorkflow}
                  className="inline-flex justify-center w-full px-4 py-2 mt-2 text-sm font-medium text-red-700 bg-white border border-red-300 rounded-md shadow-sm hover:bg-red-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500"
                >
                  Clear Workflow
                </button>
              )}
            </div>
            {/* End Action Buttons Panel */}
            <div className="flex flex-wrap gap-2 mt-3 text-xs">
              <div
                className="flex items-center p-1 rounded"
                style={{ backgroundColor: `${NODE_COLORS.source}20` }}
              >
                <div
                  className="w-3 h-3 mr-1 rounded-full"
                  style={{ backgroundColor: NODE_COLORS.source }}
                ></div>
                <span>Source</span>
              </div>
              <div
                className="flex items-center p-1 rounded"
                style={{ backgroundColor: `${NODE_COLORS.transform}20` }}
              >
                <div
                  className="w-3 h-3 mr-1 rounded-full"
                  style={{ backgroundColor: NODE_COLORS.transform }}
                ></div>
                <span>Transform</span>
              </div>
              <div
                className="flex items-center p-1 rounded"
                style={{
                  backgroundColor: `${NODE_COLORS['flow-conditional']}20`,
                }}
              >
                <div
                  className="w-3 h-3 mr-1 rounded-full"
                  style={{ backgroundColor: NODE_COLORS['flow-conditional'] }}
                ></div>
                <span>Conditional</span>
              </div>
              <div
                className="flex items-center p-1 rounded"
                style={{ backgroundColor: `${NODE_COLORS['flow-loop']}20` }}
              >
                <div
                  className="w-3 h-3 mr-1 rounded-full"
                  style={{ backgroundColor: NODE_COLORS['flow-loop'] }}
                ></div>
                <span>Loop</span>
              </div>
              <div
                className="flex items-center p-1 rounded"
                style={{ backgroundColor: `${NODE_COLORS.interaction}20` }}
              >
                <div
                  className="w-3 h-3 mr-1 rounded-full"
                  style={{ backgroundColor: NODE_COLORS.interaction }}
                ></div>
                <span>Interaction</span>
              </div>
            </div>
          </Panel>

          <Panel position="bottom-center" className="p-2 mb-4 bg-white rounded shadow">
            <div className="text-xs text-gray-500">
              <kbd className="px-1 py-0.5 bg-gray-100 border border-gray-300 rounded">Delete</kbd>{' '}
              to remove node •
              <kbd className="ml-2 px-1 py-0.5 bg-gray-100 border border-gray-300 rounded">
                Shift
              </kbd>{' '}
              + click to select •
              <kbd className="ml-2 px-1 py-0.5 bg-gray-100 border border-gray-300 rounded">
                Ctrl
              </kbd>{' '}
              + drag to select multiple
            </div>
          </Panel>
        </ReactFlow>
      </div>

      {/* --- Context Menu Component --- */}
      {menu && (
        <ContextMenu
          id={menu.id}
          top={menu.top}
          left={menu.left}
          type={menu.type}
          onClose={() => setMenu(null)}
        />
      )}
      {/* --- End Context Menu Component --- */}

      {/* --- Import Modal Component --- */}
      {isImportModalOpen && (
        <ImportModal
          isOpen={isImportModalOpen}
          onClose={() => setIsImportModalOpen(false)}
          availablePlugins={availablePlugins}
        />
      )}
      {/* --- End Import Modal Component --- */}

      {/* --- Configuration Modal Component --- */}
      {configNodeId && (
        <ConfigurationModal
          isOpen={!!configNodeId}
          onClose={() => setConfigNodeId(null)}
          plugin={nodes.find(node => node.id === configNodeId)?.data || null}
          nodeId={configNodeId}
          onSave={updateNodeConfiguration}
        />
      )}
      {/* --- End Configuration Modal Component --- */}
    </div>
  );
}

// --- Context Menu Component Definition --- //
interface ContextMenuProps {
  id: string;
  top: number;
  left: number;
  type: 'node' | 'edge';
  onClose: () => void;
}

const ContextMenu: React.FC<ContextMenuProps> = ({ id, top, left, type, onClose }) => {
  const { removeNode, onEdgesChange } = useWorkflowStore(state => ({
    removeNode: state.removeNode,
    onEdgesChange: state.onEdgesChange,
  }));

  const handleDelete = () => {
    console.log(`[ContextMenu] Deleting ${type} with id: ${id}`);
    if (type === 'node') {
      removeNode(id);
    } else if (type === 'edge') {
      // Trigger edge removal via onEdgesChange, standard React Flow way
      onEdgesChange([{ type: 'remove', id }]);
    }
    onClose();
  };

  return (
    <div
      style={{ top, left }}
      className="absolute z-50 bg-white border border-gray-200 rounded shadow-md"
      // onClick={(e) => e.stopPropagation()} // Prevent closing when clicking inside menu
    >
      <button
        onClick={handleDelete}
        className="block w-full px-4 py-2 text-sm text-left text-red-600 hover:bg-red-50"
      >
        Delete {type === 'node' ? 'Node' : 'Edge'}
      </button>
      {/* Add other context menu items here if needed */}
    </div>
  );
};
// --- End Context Menu Component Definition --- //

function App() {
  return (
    <ReactFlowProvider>
      <WorkflowBuilder />
    </ReactFlowProvider>
  );
}

export default App;
